/** @odoo-module **/
import { Component, onWillStart, onWillDestroy, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu } from "@jakh_core/navigation";

const normalize = (value) => String(value || "").normalize("NFKD").replace(/[\u0300-\u036f\u064b-\u065f\u0670]/g, "").toLocaleLowerCase();

export function documentationMatches(query, values) {
    const text = normalize(values.flat(Infinity).join(" "));
    return normalize(query).trim().split(/\s+/).every((word) => text.includes(word));
}

/* Texts name the controls of the screen between two stars. */
export function guideParts(text) {
    return String(text || "").split("**").map((part, index) => ({ text: part, strong: index % 2 === 1 })).filter((part) => part.text);
}

/* The contents: every area of the side menu with its articles, its complete tasks and its screens in their groups.
   A screen that has its page in the manual opens that page, any other screen opens its live reference. */
export function documentationContents(index) {
    const areas = new Map(), pageOf = new Map(), placed = new Set();
    const area = (title) => {
        if (!areas.has(title)) areas.set(title, { title, articles: [], guides: [], groups: new Map() });
        return areas.get(title);
    };
    const add = (names, row) => {
        const group = names.length > 2 ? names.slice(1, -1).join(" › ") : "";
        const groups = area(names[0]).groups;
        if (!groups.has(group)) groups.set(group, []);
        groups.get(group).push({ ...row, area: names[0], group });
    };
    for (const page of index.pages || []) for (const screen of page.screens) pageOf.set(screen, page);
    for (const screen of index.screens || []) {
        if (!screen.has_action) continue;
        const page = pageOf.get(screen.id), names = screen.names || [screen.area, screen.title];
        if (page && placed.has(page.key)) continue;
        if (page) placed.add(page.key);
        add(names, page ? { kind: "page", key: page.key, title: page.title, note: page.purpose, words: screen.keywords }
            : { kind: "screen", key: screen.id, title: screen.title, note: "", words: screen.keywords });
    }
    for (const page of index.pages || []) if (!placed.has(page.key)) add(page.path, { kind: "page", key: page.key, title: page.title, note: page.purpose, other: true });
    for (const guide of index.guides || []) {
        const title = guide.path?.[0];
        if (title) area(title).guides.push({ kind: "guide", key: guide.key, title: guide.title, note: guide.when, area: title, group: "", mine: guide.mine });
    }
    for (const article of index.articles || []) {
        // The area where most of its screens are: the store article also explains one screen of Manufacturing.
        const homes = new Map();
        for (const row of index.screens || []) if (row.article === article.key && row.has_action) homes.set(row.area, (homes.get(row.area) || 0) + 1);
        const home = [...homes].reduce((best, one) => one[1] > (best?.[1] || 0) ? one : best, null);
        const title = article.home || home?.[0] || (index.pages || []).find((row) => row.article === article.key)?.path[0] || index.screens?.[0]?.area || "";
        area(title).articles.push({ kind: "article", key: article.key, title: article.title, note: article.purpose, area: title, group: "" });
    }
    return [...areas.values()].map((row) => {
        const groups = [...row.groups].map(([title, rows]) => ({ key: title || "-", title, rows }));
        return { ...row, groups, rows: [...row.articles, ...row.guides, ...groups.flatMap((group) => group.rows)] };
    });
}

export class JakhGuides extends Component {
    static template = "jakh_core.Guides";
    props = useProps(standardActionServiceProps);
    state = proxy({ index: null, query: "", kind: "home", key: null, openArea: null, contents: false, page: null, screen: null, zoom: null,
        loading: false, indexFailed: false, failed: false, tab: "0" });
    contents = [];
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
            if (this.alive) this.useIndex(result);
        } catch { if (this.alive) this.state.indexFailed = true; }
    }
    useIndex(index) {
        this.contents = documentationContents(index);
        this.state.index = index;
        // A screen may open one text directly (the Delegations screen opens the article "approvals", R44).
        const { jakh_article: article, jakh_page: page } = this.props?.action?.context || {};
        if (page) return this.choose("page", page);
        if (article) this.choose("article", article);
    }

    // ---------------------------------------------------------------- what is open

    find(kind, key) { return this.contents.flatMap((area) => area.rows).find((row) => row.kind === kind && row.key === key); }
    get current() { return this.find(this.state.kind, this.state.key); }
    get area() { return this.contents.find((row) => row.title === (this.state.kind === "area" ? this.state.key : this.current?.area)); }
    get guide() { return this.state.kind === "guide" && this.state.index?.guides?.find((row) => row.key === this.state.key); }
    get article() { return this.state.index?.articles?.find((row) => row.key === (this.state.kind === "article" ? this.state.key : this.selectedMenu?.article)); }
    get selectedMenu() { return this.state.kind === "screen" ? this.state.index?.screens.find((row) => row.id === this.state.key) : undefined; }
    get pageScreen() { return this.state.index?.pages?.find((row) => row.key === this.state.key)?.screens[0]; }
    get tab() { return this.state.screen?.tabs.find((row) => row.key === this.state.tab); }
    get children() { return (this.state.index?.screens || []).filter((row) => this.state.screen?.children.includes(row.id)); }
    get articleRows() { return (this.area?.rows || []).filter((row) => row.kind !== "article" && this.topicOf(row) === this.article?.key); }
    topicOf(row) {
        const list = { page: "pages", guide: "guides", screen: "screens" }[row.kind];
        return this.state.index?.[list]?.find((one) => (row.kind === "screen" ? one.id : one.key) === row.key)?.article;
    }
    rows(kind, keys) { return (keys || []).map((key) => this.find(kind, key)).filter(Boolean); }
    isOpen(row) { return this.state.kind === row.kind && this.state.key === row.key; }
    parts(text) { return guideParts(text); }
    /* An area in parts that open and close: how it works, complete tasks, then its screens as the side menu groups them. */
    sections(area) {
        return [{ key: "articles", title: this.labels.concepts, rows: area.articles }, { key: "guides", title: this.labels.guides, rows: area.guides },
            ...area.groups.map((group) => ({ ...group, title: group.title || this.labels.screens }))].filter((part) => part.rows.length);
    }
    get mine() { return this.contents.flatMap((area) => area.guides).filter((row) => row.mine); }
    /* The page before and after this one, in the order of the contents. */
    beside(step) {
        const rows = this.contents.flatMap((area) => area.rows), at = rows.findIndex((row) => this.isOpen(row));
        return at < 0 ? undefined : rows[at + step];
    }
    get outline() {
        const { labels, state } = this, page = state.kind === "page" ? state.page : null, out = [];
        const add = (id, title, shown) => { if (shown) out.push({ id, title }); };
        if (page) {
            add("when", labels.whenUse, true); add("setup", labels.firstTime, page.setup.length); add("steps", labels.stepByStep, page.shots.length);
            add("clip", labels.watch, page.clip); add("example", labels.example, page.example); add("after", labels.after, page.after);
            add("mistakes", labels.mistakes, page.mistakes.length); add("fields", labels.fieldTable, page.fields.length); add("buttons", labels.buttonTable, page.buttons.length);
            add("words", labels.words, page.terms.length); add("related", labels.relatedPages, page.related.length || page.tasks.length);
        } else if (state.kind === "article" && this.article) {
            add("purpose", labels.purpose, true); add("steps", labels.steps, true); add("related", labels.howTo, this.articleRows.length);
            add("pictures", labels.pictures, this.article.pictures?.length); add("checks", labels.checks, true); add("words", labels.terms, true);
        } else if (this.guide) {
            add("steps", labels.stepByStep, true); add("after", labels.after, true); add("mistakes", labels.different, this.guide.help.length);
        }
        return out;
    }
    get trail() {
        const row = this.current, area = this.area;
        return [area && { title: area.title, open: () => this.choose("area", area.title) }, row?.group && { title: row.group }].filter(Boolean);
    }

    // ---------------------------------------------------------------- search

    get results() {
        if (!this.state.query.trim()) return [];
        const index = this.state.index, guides = new Map((index?.guides || []).map((row) => [row.key, row])), articles = new Map((index?.articles || []).map((row) => [row.key, row]));
        const text = (row) => {
            if (row.kind === "guide") { const one = guides.get(row.key); return [one.when, one.path, one.who, one.result, one.shots.map((shot) => shot.steps.map((step) => step.text)), one.help.map((line) => [line.title, line.text])]; }
            if (row.kind === "article") { const one = articles.get(row.key); return [one.purpose, one.steps, one.checks, one.terms, (one.pictures || []).map((picture) => picture.caption)]; }
            return [row.note, row.words];
        };
        // "gate" means a gate before it means a part of "aggregate".
        const words = normalize(this.state.query).trim().split(/\s+/);
        const startsWord = (values) => { const all = " " + normalize(values.flat(Infinity).join(" ")).replace(/[^\p{L}\p{N}]+/gu, " "); return words.every((word) => all.includes(" " + word)); };
        return this.contents.flatMap((area) => area.rows).filter((row) => documentationMatches(this.state.query, [row.title, row.area, row.group, text(row)]))
            .map((row) => ({ ...row, rank: documentationMatches(this.state.query, [row.title]) ? 2 : startsWord([row.title, row.note, text(row)]) ? 1 : 0 }))
            .sort((a, b) => b.rank - a.rank);
    }
    kindLabel(row) { return { guide: this.labels.guides, article: this.labels.concepts, page: this.labels.menu, screen: this.labels.screens }[row.kind]; }

    // ---------------------------------------------------------------- moving about

    toggleArea(title) { this.state.openArea = this.state.openArea === title ? null : title; }
    async choose(kind, key) {
        const token = ++this.generation;
        Object.assign(this.state, { kind, key, query: "", page: null, screen: null, zoom: null, loading: false, failed: false, contents: false, tab: "0" });
        this.state.openArea = this.area?.title ?? this.state.openArea;
        this.showTop();
        const call = { page: ["get_page", "page"], screen: ["get_screen", "screen"] }[kind];
        if (!call) return;
        this.state.loading = true;
        try {
            const result = await this.orm.call("jakh.documentation", call[0], [key]);
            if (this.alive && token === this.generation) this.state[call[1]] = result;
        } catch { if (this.alive && token === this.generation) this.state.failed = true; }
        finally { if (this.alive && token === this.generation) this.state.loading = false; }
    }
    showTop() {
        globalThis.requestAnimationFrame?.(() => {
            const body = document.querySelector(".jakh-doc-body"), top = body?.getBoundingClientRect().top;
            if (top < 0 || top > window.innerHeight / 2) body.scrollIntoView();
            document.querySelector(".jakh-doc-contents .is-active")?.scrollIntoView({ block: "nearest" });
        });
    }
    goTo(id) { document.getElementById("jakh-doc-" + id)?.scrollIntoView({ behavior: "smooth" }); }
    openScreen(id) {
        const menu = this.menu.getAll().find((row) => row.id === id);
        const target = menu && (menu.actionID ? menu : getFirstActionMenu(this.menu.getMenuAsTree(id)));
        if (target) return this.menu.selectMenu(target);
    }

    // ---------------------------------------------------------------- enlarged pictures

    get pictures() {
        if (this.state.kind === "page") return (this.state.page?.shots || []).map((shot) => ({ src: shot.picture, title: shot.alt }));
        if (this.guide) return this.guide.shots.map((shot) => ({ src: shot.picture, title: this.guide.title }));
        return (this.article?.pictures || []).map((picture) => ({ src: picture.src, title: picture.caption }));
    }
    enlarge(src) {
        this.state.zoom = { at: this.pictures.findIndex((row) => row.src === src), full: false };
        this.from = globalThis.document?.activeElement;
        // The dialog is on the page after the next drawing.
        globalThis.requestAnimationFrame?.(() => globalThis.requestAnimationFrame(() => document.querySelector(".jakh-doc-zoom")?.focus()));
    }
    shrink() { this.state.zoom = null; this.from?.focus?.(); }
    turn(step) {
        const count = this.pictures.length;
        this.state.zoom = { at: (this.state.zoom.at + step + count) % count, full: false };
    }
    onZoomKey(ev) {
        const forward = globalThis.document?.documentElement.dir === "rtl" ? "ArrowLeft" : "ArrowRight";
        if (ev.key === "Escape") this.shrink();
        else if (["ArrowLeft", "ArrowRight"].includes(ev.key)) this.turn(ev.key === forward ? 1 : -1);
        else return;
        ev.preventDefault(); ev.stopPropagation();
    }
}
registry.category("actions").add("jakh_guides", JakhGuides);
