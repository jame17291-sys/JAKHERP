/** @odoo-module **/
import { Component, t, useProps } from "@odoo/owl";
import { useChart } from "@web/core/utils/chart_hook";
import { user } from "@web/core/user";

/** JAKH chart colours: deep teal for figures, orange for warnings and forecasts, red only for problems. */
export const JAKH_COLORS = {
    teal: "#146e65", tealSoft: "#8fc3ba", orange: "#d97706", red: "#b42318", slate: "#64748b", grid: "#e6ecea", ink: "#20333b",
};

function locale() {
    return (user.context.lang || "en_US").replace("_", "-");
}

/** Axis and tooltip text for a value: compact money (AED 1.2M), a percentage or a count. */
export function formatChartValue(value, unit, currency, compact = true) {
    if (value === null || value === undefined) {
        return "";
    }
    if (unit === "currency" && currency) {
        return new Intl.NumberFormat(locale(), {
            style: "currency", currency, maximumFractionDigits: compact && Math.abs(value) >= 1000 ? 1 : 0,
            ...(compact && Math.abs(value) >= 1000 ? { notation: "compact" } : {}),
        }).format(value);
    }
    if (unit === "percent") {
        return `${new Intl.NumberFormat(locale(), { maximumFractionDigits: 0 }).format(value)}%`;
    }
    return new Intl.NumberFormat(locale(), { maximumFractionDigits: 0 }).format(value);
}

/**
 * A Chart.js configuration (the chart library already in the web bundle) from plain series:
 * {kind: "bar" | "line" | "doughnut", labels: [...], series: [{label, values, color, dashed}], unit, currency,
 *  horizontal, stacked, max, rtl}. Missing values (null) are gaps, never zero.
 */
export function chartConfig(spec) {
    const { kind = "bar", labels = [], series = [], unit = "currency", currency, horizontal = false, stacked = false, max } = spec;
    const rtl = spec.rtl ?? (user.context.lang || "").startsWith("ar");
    const format = (value) => formatChartValue(value, unit, currency);
    const datasets = series.map((item, index) => {
        const color = item.color || [JAKH_COLORS.teal, JAKH_COLORS.orange, JAKH_COLORS.slate][index % 3];
        if (kind === "doughnut") {
            return { label: item.label, data: item.values, backgroundColor: item.colors || [JAKH_COLORS.teal], borderWidth: 2, borderColor: "#ffffff" };
        }
        return {
            label: item.label, data: item.values, backgroundColor: item.colors || color, borderColor: color,
            borderWidth: kind === "line" ? 2.5 : 0, borderRadius: kind === "bar" ? 6 : 0, borderDash: item.dashed ? [6, 4] : [],
            pointRadius: kind === "line" ? 3 : 0, tension: 0.25, spanGaps: false, maxBarThickness: 34,
            ...(item.type ? { type: item.type } : {}),
        };
    });
    const valueAxis = {
        beginAtZero: true, stacked, grid: { color: JAKH_COLORS.grid }, border: { display: false },
        ticks: { color: JAKH_COLORS.slate, callback: (value) => format(value), maxTicksLimit: 5 },
        ...(max !== undefined ? { max } : {}),
    };
    const categoryAxis = { stacked, grid: { display: false }, border: { display: false }, ticks: { color: JAKH_COLORS.slate, autoSkip: true, maxRotation: 0 } };
    const options = {
        responsive: true, maintainAspectRatio: false, locale: locale(), animation: false,
        plugins: {
            legend: { display: series.length > 1 || kind === "doughnut", position: "bottom", rtl, labels: { boxWidth: 10, boxHeight: 10, color: JAKH_COLORS.ink } },
            tooltip: { rtl, callbacks: { label: (item) => `${item.dataset.label || item.label}: ${format(item.raw)}` } },
        },
    };
    if (kind === "doughnut") {
        options.cutout = "64%";
        options.plugins.tooltip.callbacks.label = (item) => `${item.label}: ${format(item.raw)}`;
    } else {
        options.indexAxis = horizontal ? "y" : "x";
        options.scales = horizontal
            ? { x: { ...valueAxis, reverse: rtl }, y: { ...categoryAxis } }
            : { x: { ...categoryAxis, reverse: rtl }, y: { ...valueAxis, position: rtl ? "right" : "left" } };
    }
    return { type: kind, data: { labels, datasets }, options };
}

/** A chart in a card. ``label`` names it for assistive technology; a table beside it carries the exact figures. */
export class JakhChart extends Component {
    static template = "jakh_core.Chart";
    props = useProps({ spec: t.object(), label: t.string(), height: t.number().optional(220) });
    chart = useChart(() => chartConfig(this.props.spec));
}
