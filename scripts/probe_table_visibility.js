// Read-only browser regression probe; run through the documented browser tool.
// It reads layout only. It never edits records, invokes actions or sends requests.
export function tableVisibility() {
    const cells = [...document.querySelectorAll('.o_list_table tbody td.o_data_cell')]
        .filter(cell => cell.getClientRects().length);
    const overflowing = cells.filter(cell => cell.scrollWidth > cell.clientWidth + 1);
    const clippedHeaders = [...document.querySelectorAll('.o_list_table th .text-truncate')]
        .filter(label => label.getClientRects().length && label.scrollWidth > label.clientWidth + 1);
    const headers = [...document.querySelectorAll('.o_form_statusbar, .o_statusbar_buttons')]
        .filter(node => node.getClientRects().length);
    return {
        rows: document.querySelectorAll('.o_list_table tbody .o_data_row').length,
        cells: cells.length,
        overflowingCells: overflowing.length,
        fields: [...new Set(overflowing.map(cell => cell.getAttribute('name')))],
        numericCells: cells.filter(cell => cell.classList.contains('o_list_number')).length,
        clippedHeaders: clippedHeaders.length,
        headerContained: headers.every(node => node.scrollHeight <= node.clientHeight + 1),
        viewport: [innerWidth, innerHeight],
        direction: getComputedStyle(document.body).direction,
    };
}
