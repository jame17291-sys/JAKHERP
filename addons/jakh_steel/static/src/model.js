/** @odoo-module **/
import { Component, onMounted, onWillUnmount, proxy, signal, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { Viewer } from "./viewer";

/** From grey to dark green along the work, and red for what waits for a decision. Each stage also has its name and number beside it. */
export const COLOURS = {
    planned: [203, 211, 209], cut: [244, 205, 110], made: [235, 148, 62], finished: [122, 160, 214], passed: [70, 104, 190],
    loaded: [150, 104, 190], site: [104, 186, 148], erected: [18, 120, 84], stop: [205, 52, 52], unknown: [232, 236, 235],
};

/** The steel of one project in 3D, coloured by stage. The numbers beside it say the same for anyone who cannot use the picture. */
export class JakhSteelModel extends Component {
    static template = "jakh_steel.Model";
    props = useProps(standardActionServiceProps);
    canvas = signal.ref();
    state = proxy({ loading: true, error: "", plain: false, data: { projects: [], project: false, stages: [], pieces: [], phases: [] }, hidden: [], phase: "", chosen: false });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onMounted(() => this.load(this.props.action?.context?.default_project_id || false));
        onWillUnmount(() => { this.gone = true; this.viewer?.destroy(); });
    }

    async load(project) {
        Object.assign(this.state, { loading: true, error: "", chosen: false });
        try {
            const data = await this.orm.call("jakh.steel.screen", "get_model", [Number(project) || false]);
            const shapes = [];
            for (const source of data.sources) {
                const answer = await fetch(source);
                if (!answer.ok) { throw new Error(_t("The 3D model could not be read.")); }
                shapes.push(...await answer.json());
            }
            if (this.gone) { return; }
            Object.assign(this.state, { data, phase: "", hidden: [] });
            this.byPlace = new Map(data.pieces.filter((piece) => piece.guid).map((piece) => [piece.guid, piece]));
            this.show(shapes);
        } catch (error) {
            this.state.error = error.data?.message || error.message;
        } finally {
            this.state.loading = false;
        }
    }

    show(shapes) {
        if (!this.canvas()) { return; }
        try {
            this.viewer ||= new Viewer(this.canvas(), (place) => this.choose(place));
        } catch {
            this.state.plain = true;
            return;
        }
        this.viewer.load(shapes);
        this.paint();
    }

    key(piece) { return piece.state === "live" ? piece.stage : "stop"; }
    paint() {
        const hidden = new Set(this.state.hidden), { phase, chosen } = this.state;
        this.viewer?.paint((place) => {
            const piece = this.byPlace.get(place);
            if (!piece) { return phase ? false : COLOURS.unknown; }
            if (hidden.has(this.key(piece)) || (phase && piece.phase !== phase)) { return false; }
            return chosen && chosen.id === piece.id ? [20, 30, 40] : COLOURS[this.key(piece)];
        });
    }

    get rows() {
        const rows = [...this.state.data.stages, { key: "stop", name: _t("Waiting for a decision") }];
        const pieces = this.state.data.pieces.filter((piece) => !this.state.phase || piece.phase === this.state.phase);
        return rows.map((row) => {
            const own = pieces.filter((piece) => this.key(piece) === row.key);
            return { ...row, count: own.length, tonnes: (own.reduce((sum, piece) => sum + piece.weight, 0) / 1000).toFixed(1), colour: `rgb(${COLOURS[row.key].join(",")})`,
                shown: !this.state.hidden.includes(row.key) };
        });
    }
    stageName(piece) { return this.rows.find((row) => row.key === piece.stage).name; }

    toggle(key) {
        const hidden = this.state.hidden;
        this.state.hidden = hidden.includes(key) ? hidden.filter((item) => item !== key) : [...hidden, key];
        this.paint();
    }
    setPhase(value) { this.state.phase = value; this.paint(); }
    choose(place) {
        this.state.chosen = (place && this.byPlace.get(place)) || false;
        this.paint();
    }
    openPiece() {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "jakh.steel.piece", res_id: this.state.chosen.id, views: [[false, "form"]], target: "current" });
    }
    openStage(key) {
        const domain = [["project_id", "=", this.state.data.project.id], ...(key === "stop" ? [["state", "in", ["changed", "hold"]]] : [["state", "=", "live"], ["stage", "=", key]])];
        return this.action.doAction({ type: "ir.actions.act_window", name: _t("Steel pieces"), res_model: "jakh.steel.piece", views: [[false, "list"], [false, "form"]], domain, target: "current" });
    }
}

registry.category("actions").add("jakh_steel_model", JakhSteelModel);
