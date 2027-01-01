/** @odoo-module **/
import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { recordsAction } from "@jakh_core/dashboard";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { Dialog } from "@web/core/dialog/dialog";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "jakh.workshop.board";

/** A day, as YYYY-MM-DD, moved by a number of days. Plain calendar days, so no time zone can shift them. */
export function shiftDay(day, days) {
    const moved = new Date(`${day}T00:00:00Z`);
    moved.setUTCDate(moved.getUTCDate() + days);
    return moved.toISOString().slice(0, 10);
}

/** Does a job or a waiting order match what the person typed? */
export function matches(row, query) {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    const text = [row.name, row.order, row.product, row.project, row.mark].filter(Boolean).join(" ").toLowerCase();
    return words.every((word) => text.includes(word));
}

/** One operation or waiting order: what it is, and the same move as dragging, for the keyboard and the phone. */
export class JakhPlanDialog extends Component {
    static template = "jakh_manufacturing.PlanDialog";
    static components = { Dialog };
    props = useProps();
    state = proxy({ day: "", centre: 0, error: "", busy: false });

    setup() {
        this.state.day = this.props.day;
        this.state.centre = this.props.row.centre || 0;
    }

    get row() { return this.props.row; }

    async run(step) {
        this.state.busy = true;
        this.state.error = await step();
        this.state.busy = false;
        if (!this.state.error) { this.props.close(); }
    }

    save() { return this.run(() => this.props.save(this.state.day, Number(this.state.centre))); }
    takeOff() { return this.run(() => this.props.takeOff()); }
    open() { this.props.close(); return this.props.open(); }
}

/** The planning board: work centres down, days across. Every change is checked and booked on the server. */
export class JakhPlanningBoard extends Component {
    static template = "jakh_manufacturing.PlanningBoard";
    props = useProps(standardActionServiceProps);
    state = proxy({
        loading: true, busy: false, error: "", message: "", query: "", days: 7, start: false, over: "", dragging: false,
        data: { days: [], centres: [], jobs: [], waiting: [], can_plan: false, moved: 0, today: "", start: "" },
    });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        onMounted(() => this.load());
    }

    /** Run one step and return its error, if any. The board stays as it was when a step is refused. */
    async ask(work) {
        this.state.busy = true;
        this.state.error = "";
        try {
            await work();
            return "";
        } catch (error) {
            return error.data?.message || error.message || _t("The board could not be changed.");
        } finally {
            this.state.busy = false;
            this.state.loading = false;
        }
    }

    async load() {
        this.state.error = await this.ask(async () => {
            this.state.data = await this.orm.call(MODEL, "get_board", [this.state.start || false, this.state.days]);
            this.state.start = this.state.data.start;
        });
    }

    async change(method, args) {
        const error = await this.ask(async () => { this.state.message = await this.orm.call(MODEL, method, args); });
        if (error) {
            this.state.message = "";
        } else {
            await this.load();
        }
        return error;
    }

    step(count) { this.state.start = shiftDay(this.state.start, count * this.state.days); return this.load(); }
    today() { this.state.start = false; return this.load(); }
    length(days) { this.state.days = days; return this.load(); }

    shown(row) { return matches(row, this.state.query); }
    get waiting() { return this.state.data.waiting.filter((row) => this.shown(row)); }
    jobs(centre, index) {
        return this.state.data.jobs.filter((job) => job.centre === centre.id && job.from <= index && job.to >= index && this.shown(job));
    }
    canDrop(index) { return this.state.dragging && this.state.data.days[index].date >= this.state.data.today; }
    load_of(cell) { return cell.open ? Math.min(100, Math.round((100 * cell.planned) / cell.open)) : cell.planned ? 100 : 0; }
    hours(cell) { return _t("%(planned)s of %(open)s h", { planned: cell.planned, open: cell.open }); }

    startDrag(ev, kind, row) {
        if (!row.movable) { ev.preventDefault(); return; }
        this.state.dragging = { kind, row };
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", row.order || "");
    }
    endDrag() { this.state.dragging = false; this.state.over = ""; }
    dragOver(ev, centre, index) {
        if (!this.canDrop(index)) { return; }
        ev.preventDefault();
        this.state.over = `${centre.id}:${index}`;
    }
    async drop(ev, centre, index) {
        ev.preventDefault();
        const dragged = this.state.dragging;
        this.endDrag();
        if (!dragged) { return; }
        this.state.error = await this.place(dragged.kind, dragged.row, this.state.data.days[index].date, centre.id);
    }

    place(kind, row, day, centre) {
        return kind === "order" ? this.change("plan_order", [row.order_id, day]) : this.change("move_operation", [row.id, centre, day]);
    }

    details(kind, row) {
        if (!row.order) { return; }
        const today = this.state.data.today;
        this.dialog.add(JakhPlanDialog, {
            kind, row, today, day: row.day > today ? row.day : today,
            save: (day, centre) => this.place(kind, row, day, centre),
            takeOff: () => this.change("take_off", [row.order_id]),
            open: () => this.action.doAction({ type: "ir.actions.act_window", res_model: "mrp.production", res_id: row.order_id,
                views: [[false, "form"]], target: "current" }),
        });
    }

    async planWaiting() { this.state.error = await this.change("plan_waiting", []); }
    async moveLost() { this.state.error = await this.change("move_lost", []); }
}

/** The workshop now: shown above the sections on the first page of Manufacturing. */
export class JakhManufacturingOverview extends Component {
    static template = "jakh_manufacturing.Overview";
    props = useProps();
    state = proxy({ data: { figures: [], waiting: [], centres: false }, error: "" });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onMounted(async () => {
            try {
                this.state.data = await this.orm.call("jakh.dashboard", "get_manufacturing", []);
            } catch (error) {
                this.state.error = error.data?.message || _t("The workshop figures could not be loaded. The screens below still work.");
            }
        });
    }

    async openRecords(card) { return this.action.doAction(await recordsAction(card)); }
    openBoard() { return this.action.doAction("jakh_manufacturing.action_board"); }
    load(centre) { return Math.min(centre.load, 100); }
    hours(centre) { return !centre.open && !centre.planned ? _t("Closed today") : _t("%(planned)s of %(open)s hours today", { planned: centre.planned, open: centre.open }); }
}

registry.category("actions").add("jakh_planning_board", JakhPlanningBoard);
registry.category("jakh_area_overviews").add("mrp.menu_mrp_root", JakhManufacturingOverview);
