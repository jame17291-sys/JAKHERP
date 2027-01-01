/** @odoo-module **/
import { Component, proxy, t, useProps } from "@odoo/owl";
import { JakhWorkshopScreen } from "./screen";

/** The files of the released drawing, opened inside the workshop screen. Pictures and PDF pages open here; another kind is saved. */
export class JakhWorkshopDrawing extends Component {
    static template = "jakh_manufacturing.WorkshopDrawing";
    props = useProps({ files: t.array(), notice: t.string() });
    state = proxy({ open: 0 });

    get shown() { return this.props.files.find((file) => file.id === this.state.open); }
    source(file) {
        return file.kind === "pdf" ? `/web/static/lib/pdfjs/web/viewer.html?file=${encodeURIComponent(file.url)}#pagemode=none` : file.url;
    }
    toggle(file) { this.state.open = this.state.open === file.id ? 0 : file.id; }
}

JakhWorkshopScreen.components = { ...JakhWorkshopScreen.components, JakhWorkshopDrawing };
