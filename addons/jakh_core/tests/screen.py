"""Start a new record in a real browser: choose in the boxes by typing, save, and report what the page said."""
import json

SCRIPT = """(async () => {
    const choices = %s;
    const until = async (find, what) => {
        for (let i = 0; i < 300; i++) {
            const found = find();
            if (found) { return found; }
            await new Promise((resolve) => setTimeout(resolve, 100));
        }
        const said = [...document.querySelectorAll('.modal, .o_notification')].map((node) => node.textContent).join(' ');
        const page = location.pathname + ' ' + document.body.innerText.slice(0, 400);
        throw new Error(`${what} | the page says: ${said || page}`);
    };
    const box = (name) => document.querySelector(`.o_form_view .o_field_widget[name="${name}"] input`);
    try {
        await until(() => document.querySelector('.o_form_view .o_form_button_save'), 'the form did not open');
        for (const [name, text] of choices) {
            const input = await until(() => box(name), `no box ${name}`);
            input.focus();
            input.click();
            input.value = text;
            input.dispatchEvent(new InputEvent('input', { bubbles: true }));
            const line = await until(() => [...document.querySelectorAll('.o-autocomplete--dropdown-item:not(.o_m2o_dropdown_option)')]
                .find((node) => node.textContent.includes(text)), `box ${name} does not offer ${text}`);
            (line.querySelector('.dropdown-item') || line).click();
            await until(() => !document.querySelector('.o-autocomplete--dropdown-menu') && box(name).value.includes(text), `box ${name} did not take ${text}`);
        }
        (await until(() => document.querySelector('.o_form_button_save'), 'no Save button')).click();
        await until(() => /[/][0-9]+$/.test(location.pathname), 'the record was not saved');
        console.log('test successful');
    } catch (error) {
        console.error('SCREEN: ' + error.message);
    }
})()"""


def start_on_screen(case, user, action, choices, **defaults):
    """Open the action's new record as this person, with the plain facts filled in, and choose the linked records by
    typing. Needs a test class with Odoo's browser (HttpCase); without a browser on the machine the test is skipped.

    The ready check must give exactly true: the framework reads an element as not ready and waits in vain."""
    window = case.env.ref(action).sudo().copy({'context': repr({'default_' + name: value for name, value in defaults.items()})})
    model = case.env[window.res_model].sudo()
    before = model.search([])
    case.browser_js('/jakh/action-%s/new' % window.id, SCRIPT % json.dumps(choices),
                    ready="document.readyState === 'complete' && location.pathname.endsWith('/new')", login=user.login, timeout=120,
                    error_checker=lambda message: 'SCREEN: ' in message)
    return model.search([]) - before
