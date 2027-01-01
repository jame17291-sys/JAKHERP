// Emails a customer gets about their own account: a request received, answered or resolved, an order signed,
// a milestone ready, notice received, the renewal, a shared document, access removed. Each in the person's
// language, only to people with access, and every sign-in link goes to one person alone, never in a copy.
import { all, get, insert } from './db.mjs';
import { businessSettings } from './common.mjs';
import { isEmail } from './mailer.mjs';

const TEXTS = {
  en: {
    hello: name => `Hello ${name},`, regards: legal => `Kind regards,\n${legal}`, open: 'Open it here (the link works once, within 7 days)', openReply: 'Reply to this email, or open it here (the link works once, within 7 days)',
    request: d => [`We have your request ${d.number}`, `Thank you. We have your request "${d.subject}" with the number ${d.number}. We answer in the portal and by email.${d.times ? `\n\nHow fast we answer:\n${d.times}` : ''}${d.phone ? `\n\nFor an urgent request, also call ${d.phone}.` : ''}`],
    request_copy: d => [`New request ${d.number} from ${d.who}`, `${d.who} sent us the request "${d.subject}". Its number is ${d.number}.`],
    answer: d => [`Reply on your request ${d.number}`, `${d.body}${d.files ? `\n\nAttached in the portal: ${d.files}` : ''}`],
    resolved: d => [`Resolved: your request ${d.number}`, `Your request "${d.subject}" is resolved. If anything is still not right, reply and we open it again.`],
    closed: d => [`Closed: your request ${d.number}`, `Your request "${d.subject}" is closed. If you need more help with it, send us a new request.`],
    signed: d => [`Your signed order ${d.number}`, `Thank you. You accepted quotation ${d.number} for ${d.amount} (the first term in total) on ${d.date}.${d.attached ? ' Your signed copy is attached.' : ''} We will be in touch about the next steps.`],
    notice: d => [`We have your notice not to renew`, `We have your notice of ${d.date} that ${d.company} does not want to renew JAKH ERP.${d.late ? ` The last day to give notice for this term was ${d.late}, so we will confirm in writing when it takes effect.` : d.end ? ` The subscription ends on ${d.end}.` : ''} Until then everything works as now. After the last day we hand you a final backup within ${d.days} days.`],
    milestone: d => [`Ready for your acceptance: ${d.title}`, `${d.title} is ready. Please accept it in the portal, or write what is still missing, by ${d.by}.`],
    milestone_accepted: d => [`Accepted: ${d.title}`, `Thank you. ${d.who} accepted ${d.title} on ${d.date}.`],
    renewal: d => [`Your JAKH ERP subscription renews after ${d.end}`, `The current term of your JAKH ERP subscription ends on ${d.end}. It then renews by itself for ${d.months} months, for ${d.users} users at ${d.price} per user per month.\n\nIf you want to carry on, you do not need to do anything. If you want fewer users or do not want to renew, tell us in the portal by ${d.by}.`],
    renewed: d => [`Your JAKH ERP subscription is renewed`, `Your JAKH ERP subscription has renewed. The new term ends on ${d.end}, for ${d.users} users at ${d.price} per user per month. Thank you for staying with us.`],
    price: d => [`Your JAKH ERP price from ${d.from}`, `From ${d.from}, when the next term starts, the price of your JAKH ERP subscription is ${d.price} per user per month (now ${d.now}). Until then nothing changes.\n\nIf you do not want to renew at this price, tell us in the portal by ${d.by}.`],
    document: d => [`New in your portal: ${d.title}`, `We shared a document with you: ${d.title}. You find it under Documents.`],
    note: d => [`Service note, ${d.month}`, `Your service note for ${d.month} is ready. It covers availability, backups, hosting and the maintenance hours used and left.`],
    removed: d => [`Your access to the JAKH portal has ended`, `Your access to the JAKH customer portal of ${d.company} was removed${d.who ? ` by ${d.who}` : ''}. If this is a mistake, ask an admin of your company or reply to this email.`],
    removed_copy: d => [`Portal access removed: ${d.name}`, `${d.who} removed the portal access of ${d.name} (${d.email}) at ${d.company}. If you did not expect this, reply to this email.`],
    role: d => [`Your access to the JAKH portal changed`, `${d.who} changed your access to the JAKH customer portal of ${d.company}. You are now ${d.role === 'admin' ? 'an admin: you can accept quotations, give notice and manage people' : 'a member: you see everything, and an admin accepts quotations and gives notice'}.`],
  },
  ar: {
    hello: name => `مرحباً ${name}،`, regards: legal => `مع خالص التحية،\n${legal}`, open: 'افتحوه من هنا (الرابط صالح لمرة واحدة خلال 7 أيام)', openReply: 'ردّوا على هذه الرسالة، أو افتحوه من هنا (الرابط صالح لمرة واحدة خلال 7 أيام)',
    request: d => [`وصلنا طلبكم ${d.number}`, `شكراً لكم. وصلنا طلبكم "${d.subject}" ورقمه ${d.number}. نرد عليكم في البوابة وبالبريد الإلكتروني.${d.times ? `\n\nسرعة الرد:\n${d.times}` : ''}${d.phone ? `\n\nللطلبات العاجلة اتصلوا أيضاً على ${d.phone}.` : ''}`],
    request_copy: d => [`طلب جديد ${d.number} من ${d.who}`, `أرسل ${d.who} إلينا الطلب "${d.subject}" ورقمه ${d.number}.`],
    answer: d => [`رد على طلبكم ${d.number}`, `${d.body}${d.files ? `\n\nمرفق في البوابة: ${d.files}` : ''}`],
    resolved: d => [`تم حل طلبكم ${d.number}`, `تم حل طلبكم "${d.subject}". إذا بقي ما يحتاج إلى تصحيح فردّوا علينا وسنعيد فتحه.`],
    closed: d => [`أُغلق طلبكم ${d.number}`, `أُغلق طلبكم "${d.subject}". إذا احتجتم إلى مساعدة إضافية فأرسلوا إلينا طلباً جديداً.`],
    signed: d => [`طلبكم الموقّع ${d.number}`, `شكراً لكم. قبلتم عرض السعر ${d.number} بمبلغ ${d.amount} (إجمالي المدة الأولى) في ${d.date}.${d.attached ? ' نسختكم الموقّعة مرفقة.' : ''} وسنتواصل معكم بشأن الخطوات التالية.`],
    notice: d => [`وصلنا إشعاركم بعدم التجديد`, `وصلنا إشعاركم بتاريخ ${d.date} بأن ${d.company} لا ترغب في تجديد JAKH ERP.${d.late ? ` كان آخر يوم لتقديم الإشعار عن هذه المدة ${d.late}، لذلك سنؤكد لكم كتابياً تاريخ سريانه.` : d.end ? ` ينتهي الاشتراك في ${d.end}.` : ''} وحتى ذلك الحين يعمل كل شيء كالمعتاد، ثم نسلّمكم نسخة احتياطية نهائية خلال ${d.days} يوماً بعد اليوم الأخير.`],
    milestone: d => [`جاهزة لقبولكم: ${d.title}`, `${d.title} جاهزة. يرجى قبولها في البوابة أو كتابة ما ينقص حتى ${d.by}.`],
    milestone_accepted: d => [`تم القبول: ${d.title}`, `شكراً لكم. قبل ${d.who} ${d.title} في ${d.date}.`],
    renewal: d => [`يتجدد اشتراككم في JAKH ERP بعد ${d.end}`, `تنتهي المدة الحالية لاشتراككم في JAKH ERP في ${d.end}، ثم يتجدد تلقائياً لمدة ${d.months} شهراً لعدد ${d.users} مستخدماً بسعر ${d.price} لكل مستخدم شهرياً.\n\nإذا رغبتم في الاستمرار فلا حاجة إلى أي إجراء. وإذا أردتم تقليل عدد المستخدمين أو عدم التجديد فأخبرونا عبر البوابة حتى ${d.by}.`],
    renewed: d => [`تم تجديد اشتراككم في JAKH ERP`, `تجدد اشتراككم في JAKH ERP، وتنتهي المدة الجديدة في ${d.end} لعدد ${d.users} مستخدماً بسعر ${d.price} لكل مستخدم شهرياً. شكراً لاستمراركم معنا.`],
    price: d => [`سعر JAKH ERP اعتباراً من ${d.from}`, `اعتباراً من ${d.from}، مع بداية المدة التالية، يصبح سعر اشتراككم في JAKH ERP ${d.price} لكل مستخدم شهرياً (السعر الحالي ${d.now}). ولا يتغير شيء قبل ذلك.\n\nإذا لم ترغبوا في التجديد بهذا السعر فأخبرونا عبر البوابة حتى ${d.by}.`],
    document: d => [`جديد في بوابتكم: ${d.title}`, `شاركنا معكم مستنداً: ${d.title}. تجدونه في قسم المستندات.`],
    note: d => [`تقرير الخدمة، ${d.month}`, `تقرير الخدمة لشهر ${d.month} جاهز، ويشمل توفر الخدمة والنسخ الاحتياطية والاستضافة وساعات الصيانة المستخدمة والمتبقية.`],
    removed: d => [`انتهت صلاحية دخولكم إلى بوابة JAKH`, `أُلغيت صلاحية دخولكم إلى بوابة عملاء JAKH الخاصة بـ ${d.company}${d.who ? ` من ${d.who}` : ''}. إذا كان ذلك خطأً فاسألوا أحد المسؤولين في شركتكم أو ردّوا على هذه الرسالة.`],
    removed_copy: d => [`إلغاء صلاحية الدخول إلى البوابة: ${d.name}`, `ألغى ${d.who} صلاحية دخول ${d.name} (${d.email}) إلى بوابة ${d.company}. إذا لم تتوقعوا ذلك فردّوا على هذه الرسالة.`],
    role: d => [`تغيّرت صلاحيتكم في بوابة JAKH`, `غيّر ${d.who} صلاحيتكم في بوابة عملاء JAKH الخاصة بـ ${d.company}. أنتم الآن ${d.role === 'admin' ? 'مسؤول: يمكنكم قبول عروض الأسعار وتقديم الإشعارات وإدارة الأشخاص' : 'عضو: تطّلعون على كل شيء، ويقبل المسؤول عروض الأسعار ويقدّم الإشعارات'}.`],
  },
};

const FROM_TICKET = new Set(['request', 'request_copy', 'answer', 'resolved']);

/** issueLink(portalUserId, path, { days }) comes from the portal. */
export function createPortalMail({ db, now, mailer, issueLink }) {
  const arabicOf = person => person.language === 'ar';

  /** One email to one person; facts may be a function of the language. Returns whether it went. */
  async function send(person, key, facts = {}, { path = '', attachments = [] } = {}) {
    if (!mailer || !person || !isEmail(person.email)) return false;
    const settings = businessSettings(db);
    const language = arabicOf(person) ? 'ar' : 'en';
    const words = TEXTS[language];
    const [subject, body] = words[key]({ ...(typeof facts === 'function' ? facts(language) : facts), attached: attachments.length > 0 });
    // With a support address (Brevo inbound), a reply to a request's email is added to it: its number is in the subject.
    const replies = FROM_TICKET.has(key) && settings.inbound_address && settings.inbound_key_sha256;
    const tail = path ? `\n\n${replies ? words.openReply : words.open}:\n${issueLink(person.id, path, { days: 7 })}` : '';
    const row = { kind: 'portal', record_id: null, company_id: person.company_id ?? null, to_address: person.email, cc: null, subject, body, attachment: attachments[0]?.name || null, user_id: null,
      created_at: new Date(now()).toISOString() };
    try {
      await mailer({ to: person.email, fromName: settings.legal_name, replyTo: (replies ? settings.inbound_address : settings.business_email) || undefined, subject,
        text: `${words.hello(String(person.name || '').split(' ')[0])}\n\n${body}${tail}\n\n${words.regards(settings.legal_name)}`, ...(attachments.length ? { attachments } : {}) });
      insert(db, 'emails', { ...row, status: 'sent' });
      return true;
    } catch {
      console.warn(JSON.stringify({ event: 'crm_portal_mail_failure', kind: key }));
      insert(db, 'emails', { ...row, status: 'failed', error: 'provider-refused' });
      return false;
    }
  }

  const people = (sql, ...params) => all(db, `SELECT * FROM portal_users WHERE active = 1 AND ${sql} ORDER BY main_contact DESC, id`, ...params);
  const admins = companyId => people("company_id = ? AND role = 'admin'", companyId);
  /** Who gets JAKH's answers on a request: who raised it, who wrote in it, and who asked for all of them. */
  const followers = ticketId => people(`company_id = (SELECT company_id FROM tickets WHERE id = ?)
    AND (all_tickets = 1 OR id = (SELECT portal_user_id FROM tickets WHERE id = ?) OR id IN (SELECT portal_user_id FROM ticket_messages WHERE ticket_id = ?))`, ticketId, ticketId, ticketId);

  return {
    send, admins, followers,
    toAdmins: async (companyId, key, facts, options) => (await Promise.all(admins(companyId).map(person => send(person, key, facts, options)))).filter(Boolean).length,
    /** A new request: the person who sent it hears that we have it; colleagues who follow every request hear of it. */
    async requestReceived(ticketId) {
      const ticket = get(db, 'SELECT * FROM tickets WHERE id = ?', ticketId);
      const settings = businessSettings(db);
      const asker = get(db, 'SELECT * FROM portal_users WHERE id = ? AND active = 1', ticket.portal_user_id);
      const path = `/portal/support/${ticket.id}`;
      await Promise.all([
        send(asker, 'request', language => ({ number: ticket.number, subject: ticket.subject, phone: settings.support_phone, times: settings[`support_times_${language}`] }), { path }),
        ...followers(ticketId).filter(person => person.id !== asker?.id).map(person => send(person, 'request_copy', { number: ticket.number, subject: ticket.subject, who: asker?.name || '' }, { path })),
      ]);
    },
    /** JAKH's answer, or the request's end, to everyone who follows it. */
    async onRequest(ticketId, key, facts = {}) {
      const ticket = get(db, 'SELECT * FROM tickets WHERE id = ?', ticketId);
      return (await Promise.all(followers(ticketId).map(person => send(person, key, { number: ticket.number, subject: ticket.subject, ...facts }, { path: `/portal/support/${ticket.id}` })))).filter(Boolean).length;
    },
  };
}
