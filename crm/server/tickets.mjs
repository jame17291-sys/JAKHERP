// Support tickets: raised by customers in the portal (questions, problems,
// requests, and structured subscription changes), answered by JAKH. Internal
// notes are never shown to the customer.
import { all, get, insert, run, touch, transaction } from './db.mjs';
import { iso, log, need, nextNumber, today } from './common.mjs';
import { HttpError, requireVersion, rules as r, validate } from './validate.mjs';
import { attach, ticketFiles } from './files.mjs';

export const TICKET_CATEGORIES = { question: 'Question', problem: 'Something is not working', request: 'Request', billing: 'Billing', access: 'Access and users', subscription: 'Subscription change' };
export const TICKET_PRIORITIES = { normal: 'Normal', high: 'High', urgent: 'Urgent: work is stopped' };
export const TICKET_STATUSES = { new: 'New', open: 'In progress', waiting: 'Waiting for the customer', resolved: 'Resolved', closed: 'Closed' };
export const OPEN_TICKET_STATUSES = ['new', 'open', 'waiting'];
export const REQUEST_KINDS = { add_users: 'Add users', reduce_users: 'Fewer users from the renewal', non_renewal: 'Notice of non-renewal' };

const NEW_TICKET = {
  subject: ['Subject', r.line(160, { required: true })],
  category: ['Topic', r.choice(TICKET_CATEGORIES, { required: true })],
  priority: ['Priority', r.choice(TICKET_PRIORITIES, { required: true })],
  body: ['Message', r.text(10000, { required: true })],
};

export function createTicket(ctx, { companyId, portalUserId = null, request = null, files = [], ...input }) {
  const values = validate(NEW_TICKET, { priority: 'normal', ...input });
  return transaction(ctx.db, () => {
    const number = nextNumber(ctx, 'tickets', 'T');
    const id = insert(ctx.db, 'tickets', { number, company_id: companyId, portal_user_id: portalUserId, subject: values.subject, category: values.category,
      priority: values.priority, status: 'new', request: request ? JSON.stringify(request) : null, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    const messageId = insert(ctx.db, 'ticket_messages', { ticket_id: id, author: portalUserId ? 'customer' : 'staff', portal_user_id: portalUserId, user_id: ctx.user?.id ?? null,
      body: values.body, internal: 0, created_at: iso(ctx) });
    attach(ctx.db, id, messageId, files, iso(ctx));
    log(ctx, 'system', `Support ticket ${number}: ${values.subject}`, { company_id: companyId });
    return { id, number };
  });
}

/** A customer's reply reopens the ticket; a JAKH reply waits for the customer unless a status is given. */
export function addMessage(ctx, ticketId, { author, body, internal = false, portalUserId = null, status = null, files = [] }) {
  const text = r.text(10000, { required: true })(body, 'body', 'Message');
  return transaction(ctx.db, () => {
    const ticket = need(get(ctx.db, 'SELECT * FROM tickets WHERE id = ?', ticketId), 'ticket');
    if (author === 'customer' && ticket.status === 'closed') throw new HttpError(400, 'This ticket is closed. Open a new one.');
    const messageId = insert(ctx.db, 'ticket_messages', { ticket_id: ticketId, author, portal_user_id: portalUserId, user_id: author === 'staff' ? ctx.user?.id ?? null : null,
      body: text, internal: internal ? 1 : 0, created_at: iso(ctx) });
    attach(ctx.db, ticketId, messageId, files, iso(ctx));
    const next = status || (internal ? ticket.status : author === 'customer' ? (ticket.status === 'new' ? 'new' : 'open') : 'waiting');
    touch(ctx.db, 'tickets', ticketId, { status: next }, iso(ctx));
    return { id: ticketId };
  });
}

export function listTickets(ctx, { status = 'open', companyId = null, assignee = '' } = {}) {
  const where = [];
  const params = [];
  if (assignee === 'me') where.push('tickets.assignee_id = ?'), params.push(ctx.user?.id ?? 0);
  else if (assignee === 'none') where.push('tickets.assignee_id IS NULL');
  if (status === 'open') where.push(`tickets.status IN (${OPEN_TICKET_STATUSES.map(() => '?').join(', ')})`), params.push(...OPEN_TICKET_STATUSES);
  else if (Object.hasOwn(TICKET_STATUSES, status)) where.push('tickets.status = ?'), params.push(status);
  if (companyId) where.push('tickets.company_id = ?'), params.push(companyId);
  return all(ctx.db, `SELECT tickets.*, companies.name AS company_name, portal_users.name AS raised_by, assignees.name AS assignee_name,
      (SELECT max(created_at) FROM ticket_messages WHERE ticket_id = tickets.id AND internal = 0) AS last_message_at,
      (SELECT author FROM ticket_messages WHERE ticket_id = tickets.id AND internal = 0 ORDER BY id DESC LIMIT 1) AS last_author
    FROM tickets JOIN companies ON companies.id = tickets.company_id LEFT JOIN portal_users ON portal_users.id = tickets.portal_user_id
    LEFT JOIN users assignees ON assignees.id = tickets.assignee_id
    ${where.length ? `WHERE ${where.join(' AND ')}` : ''}
    ORDER BY CASE tickets.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, tickets.updated_at DESC LIMIT 500`, ...params);
}

export function getTicket(ctx, id, { companyId = null, internal = true } = {}) {
  const ticket = need(get(ctx.db, `SELECT tickets.*, companies.name AS company_name, portal_users.name AS raised_by, portal_users.email AS raised_by_email,
    portal_users.language AS raised_by_language, assignees.name AS assignee_name FROM tickets JOIN companies ON companies.id = tickets.company_id
    LEFT JOIN portal_users ON portal_users.id = tickets.portal_user_id LEFT JOIN users assignees ON assignees.id = tickets.assignee_id WHERE tickets.id = ?`, id), 'ticket');
  if (companyId && ticket.company_id !== companyId) throw new HttpError(404, 'This ticket no longer exists.');
  const files = ticketFiles(ctx.db, id);
  return {
    ticket: { ...ticket, request: ticket.request ? JSON.parse(ticket.request) : null },
    messages: all(ctx.db, `SELECT ticket_messages.*, users.name AS staff_name, portal_users.name AS customer_name FROM ticket_messages
      LEFT JOIN users ON users.id = ticket_messages.user_id LEFT JOIN portal_users ON portal_users.id = ticket_messages.portal_user_id
      WHERE ticket_id = ? ${internal ? '' : 'AND internal = 0'} ORDER BY ticket_messages.id`, id)
      .map(message => ({ ...message, files: files.filter(file => file.message_id === message.id) })),
  };
}

export function updateTicket(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate({ status: ['Status', r.choice(TICKET_STATUSES)], priority: ['Priority', r.choice(TICKET_PRIORITIES)], assignee_id: ['Assigned to', r.id()] }, input, { partial: true });
  return transaction(ctx.db, () => {
    const ticket = need(get(ctx.db, 'SELECT * FROM tickets WHERE id = ?', id), 'ticket');
    if (values.assignee_id && !get(ctx.db, 'SELECT id FROM users WHERE id = ? AND active = 1', values.assignee_id)) throw new HttpError(400, 'Choose someone on the team.');
    const keys = Object.keys(values).filter(key => values[key] || (key === 'assignee_id' && Object.hasOwn(input, 'assignee_id')));
    if (!keys.length) return { id };
    const result = run(ctx.db, `UPDATE tickets SET ${keys.map(key => `${key} = ?`).join(', ')}, updated_at = ?, version = version + 1 WHERE id = ? AND version = ?`,
      ...keys.map(key => values[key]), iso(ctx), id, version);
    if (!result.changes) throw new HttpError(409, 'This ticket was changed somewhere else. It has been reloaded; please try again.');
    if (values.status && values.status !== ticket.status) {
      insert(ctx.db, 'ticket_messages', { ticket_id: id, author: 'system', body: `Status: ${TICKET_STATUSES[values.status]}.`, internal: 0, created_at: iso(ctx) });
    }
    if (keys.includes('assignee_id') && (values.assignee_id ?? null) !== ticket.assignee_id) {
      const name = values.assignee_id ? get(ctx.db, 'SELECT name FROM users WHERE id = ?', values.assignee_id).name : null;
      insert(ctx.db, 'ticket_messages', { ticket_id: id, author: 'system', body: name ? `Assigned to ${name}.` : 'No longer assigned.', internal: 1, created_at: iso(ctx) });
    }
    return { id };
  });
}

export function waitingOnUs(ctx) {
  return get(ctx.db, "SELECT count(*) AS n FROM tickets WHERE status IN ('new', 'open')").n;
}

export { today };
