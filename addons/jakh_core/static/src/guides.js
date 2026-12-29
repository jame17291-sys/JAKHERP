/** @odoo-module **/
import { Component, onWillStart, onWillDestroy, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu } from "@jakh_core/navigation";

export function documentationMatches(query, values) {
    const normalize = (value) => String(value || "").normalize("NFKD").replace(/[\u0300-\u036f\u064b-\u065f\u0670]/g, "").toLocaleLowerCase();
    const text = normalize(values.flat(Infinity).join(" "));
    return normalize(query).trim().split(/\s+/).every((word) => text.includes(word));
}

export class JakhGuides extends Component {
    static template = "jakh_core.Guides";
    props = useProps(standardActionServiceProps);
    // A screen may open one article directly (the Delegations screen opens "approvals", R44).
    state = proxy({ index: null, query: "", area: "all", mode: "articles", article: this.props.action?.context?.jakh_article || "workspace", screenId: null,
        screen: null, loading: false, indexFailed: false, screenFailed: false, tab: "0" });
    generation = 0;
    alive = true;
    setup() {
        this.orm = useService("orm");
        this.menu = useService("menu");
        this.action = useService("action");
        onWillStart(() => this.loadIndex());
        onWillDestroy(() => { this.alive = false; this.generation++; });
    }
    get labels() { return this.state.index?.labels || { title: _t("Documentation"), failed: _t("Documentation could not be loaded."), retry: _t("Try again") }; }
    async loadIndex() {
        this.state.indexFailed = false;
        try {
            const result = await this.orm.call("jakh.documentation", "get_index", []);
            if (this.alive) this.state.index = result;
        } catch { if (this.alive) this.state.indexFailed = true; }
    }
    get areas() {
        return [...new Map((this.state.index?.screens || []).map((row) => [row.area_id, { id: row.area_id, title: row.area }])).values()]
            .sort((a, b) => a.title.localeCompare(b.title));
    }
    get screens() {
        return (this.state.index?.screens || []).filter((row) => (this.state.area === "all" || String(row.area_id) === this.state.area)
            && documentationMatches(this.state.query, [row.title, row.path, row.keywords]));
    }
    get articles() {
        const topics = new Set((this.state.index?.screens || []).filter((row) => this.state.area === "all" || String(row.area_id) === this.state.area).map((row) => row.article));
        return (this.state.index?.articles || []).filter((row) => (this.state.area === "all" || topics.has(row.key) || row.key === "reference")
            && documentationMatches(this.state.query, [row.title, row.purpose, row.steps, row.checks, row.terms, (row.pictures || []).map((picture) => picture.caption)]));
    }
    get selectedMenu() { return this.state.index?.screens.find((row) => row.id === this.state.screenId); }
    get article() {
        const key = this.state.screenId ? this.selectedMenu?.article : this.state.article;
        return this.state.index?.articles.find((row) => row.key === key) || this.state.index?.articles.find((row) => row.key === "reference");
    }
    get articleScreens() { return (this.state.index?.screens || []).filter((row) => row.article === this.article?.key && row.has_action); }
    get children() { return (this.state.index?.screens || []).filter((row) => this.state.screen?.children.includes(row.id)); }
    get tab() { return this.state.screen?.tabs.find((row) => row.key === this.state.tab); }
    chooseArticle(key) { this.generation++; this.state.screenId = null; this.state.screen = null; this.state.loading = false; this.state.article = key; }
    async chooseScreen(id) {
        const token = ++this.generation;
        this.state.screenId = id; this.state.screen = null; this.state.loading = true; this.state.screenFailed = false; this.state.tab = "0";
        try {
            const result = await this.orm.call("jakh.documentation", "get_screen", [id]);
            if (this.alive && token === this.generation) this.state.screen = result;
        } catch { if (this.alive && token === this.generation) this.state.screenFailed = true; }
        finally { if (this.alive && token === this.generation) this.state.loading = false; }
    }
    openScreen(id) {
        const menu = this.menu.getAll().find((row) => row.id === id);
        const target = menu && (menu.actionID ? menu : getFirstActionMenu(this.menu.getMenuAsTree(id)));
        if (target) return this.menu.selectMenu(target);
    }
}
registry.category("actions").add("jakh_guides", JakhGuides);
