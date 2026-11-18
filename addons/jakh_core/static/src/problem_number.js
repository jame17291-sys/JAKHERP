/** @odoo-module **/
import { Component, t, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";

/**
 * The accessible name of a figure (R44): the figure alone, or the figure, the reason it is a problem and what
 * opening it does. The reason comes from the server's shared problem rules (project_health.py).
 */
export function problemLabel(text, problem) {
    if (!problem) {
        return text;
    }
    return _t("%(value)s. %(reason)s. Open the explanation.", { value: text, reason: problem.reason });
}

/**
 * A project figure that may be a problem (R44, 18 November 2026). A problem is red, carries a warning icon, shows
 * its reason as tooltip and accessible name, and opens what explains it; it is never colour alone. Any other figure
 * is plain text, and "Not enough data" is muted, never red.
 */
export class JakhProblemNumber extends Component {
    static template = "jakh_core.ProblemNumber";
    props = useProps({
        text: t.string(),
        problem: t.any().optional(),
        muted: t.boolean().optional(),
        onOpen: t.function().optional(),
    });

    get label() {
        return problemLabel(this.props.text, this.props.problem);
    }

    open(ev) {
        ev.stopPropagation();
        if (this.props.problem && this.props.onOpen) {
            return this.props.onOpen(this.props.problem);
        }
    }
}
