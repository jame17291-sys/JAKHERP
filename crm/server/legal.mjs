// Standard commercial terms. Written for JAKH (not copied from any vendor) and
// covering what SaaS providers' order terms and subscription agreements usually
// cover. They are a starting draft: the owner has them reviewed by a UAE lawyer
// before publishing. {placeholders} are filled from Settings when a document is
// shown, so a changed setting never leaves stale numbers in a template.

export const AGREEMENT_KEY = 'subscription_agreement';

export const QUOTE_TERMS = {
  en: [
    '1. Prices are in the currency shown and exclude VAT unless VAT is shown. Where VAT applies it is charged at the UAE rate in force on the invoice date.',
    '2. Subscription fees are invoiced in advance for each billing period. Invoices are payable by bank transfer within {payment_terms_days} days of the invoice date.',
    '3. The subscription starts on the date this order is accepted, unless another start date is agreed, and runs for the first term shown. It then renews for the same term unless either party gives written notice at least {notice_days} days before the end of the term.',
    '4. Users are counted as named, active users. Users added during a billing period are invoiced pro rata for the rest of that period.',
    '5. Once accepted, this quotation is an order under the JAKH Subscription Agreement (version {agreement_version}), which applies to it. Where they differ, this order prevails.',
    '6. This quotation is valid until the date shown.',
  ].join('\n'),
  ar: [
    '1. الأسعار بالعملة المذكورة ولا تشمل ضريبة القيمة المضافة ما لم تُذكر. وحيث تنطبق الضريبة تُحتسب بالنسبة المعمول بها في دولة الإمارات في تاريخ الفاتورة.',
    '2. تُصدر فواتير رسوم الاشتراك مقدماً عن كل فترة فوترة، وتُسدَّد بالتحويل المصرفي خلال {payment_terms_days} يوماً من تاريخ الفاتورة.',
    '3. يبدأ الاشتراك في تاريخ قبول هذا الطلب ما لم يُتفق على تاريخ آخر، ويستمر للمدة الأولى المذكورة، ثم يتجدد لمدة مماثلة ما لم يُخطر أحد الطرفين الآخر كتابياً قبل {notice_days} يوماً على الأقل من نهاية المدة.',
    '4. يُحتسب المستخدمون بأسمائهم كمستخدمين نشطين، ويُفوتَر المستخدمون المضافون خلال فترة الفوترة بالتناسب عن المدة المتبقية منها.',
    '5. عند قبوله يصبح هذا العرض طلباً بموجب اتفاقية اشتراك JAKH (الإصدار {agreement_version}) التي تسري عليه، وفي حال التعارض تسري أحكام هذا الطلب.',
    '6. هذا العرض صالح حتى التاريخ المذكور.',
  ].join('\n'),
};

export const AGREEMENT_TITLE = 'JAKH Subscription Agreement';

export const AGREEMENT_V1 = `This Subscription Agreement (the "Agreement") is between {legal_name} ("JAKH") and the customer named in an Order (the "Customer"). It applies to every Order that refers to it.

1. Definitions
1.1 "Order" means a quotation or order form, accepted by the Customer, that refers to this Agreement.
1.2 "Service" means JAKH ERP provided and operated by JAKH for the Customer as described in section 2.
1.3 "Customer Data" means the data and files that the Customer or its Users enter into or upload to the Service.
1.4 "User" means an individual whom the Customer allows to sign in to the Service under their own named account.
1.5 "Subscription Term" means the period stated in an Order, including any renewal of it.
1.6 "Customer Cloud" means the Google Cloud project, held in the Customer's name and billed to the Customer by Google, in which the Service runs.

2. The Service
2.1 During the Subscription Term JAKH provides the Service for the number of Users in the Order: the JAKH ERP applications; their installation and operation in the Customer Cloud; updates and new releases as JAKH makes them generally available; backups of Customer Data; and support through the JAKH customer portal and by email.
2.2 JAKH delivers any implementation, data migration, training or other services stated in an Order as described there. Unless the Order says otherwise, they are charged separately from the subscription fees.
2.3 JAKH may improve and change the Service. It will not materially reduce the core functionality the Customer uses during a Subscription Term without the Customer's agreement.

3. Customer Cloud
3.1 The Service runs in the Customer Cloud. The Customer holds the Google Cloud account, accepts Google's terms for it and pays Google directly for it; those charges are not part of JAKH's fees.
3.2 The Customer gives JAKH the access to the Customer Cloud that JAKH needs to provide the Service, and may review that access at any time. JAKH's staff use individual accounts and use that access only to provide the Service, to give support, or where the law requires.
3.3 JAKH is not responsible for unavailability caused by the Customer changing or removing JAKH's access, or by the Customer Cloud being suspended or limited.

4. Users
4.1 Fees are based on the number of named, active Users. A User account may not be shared by several people.
4.2 The Customer may add Users at any time. Added Users are invoiced pro rata for the rest of the current billing period and are included in later periods.
4.3 The Customer may reduce the number of Users with effect from the next renewal, by notice through the customer portal or by email.
4.4 JAKH may check the number of active Users. If it exceeds the number in the Order, JAKH may invoice the difference from the date the excess began.

5. Fees and payment
5.1 The Customer pays the fees in each Order. Subscription fees are invoiced in advance for each billing period; other services are invoiced as the Order states.
5.2 Invoices are payable by bank transfer within {payment_terms_days} days of the invoice date, in the invoice's currency, without set-off and net of the Customer's bank charges.
5.3 If an undisputed invoice is still unpaid {suspension_days} days after its due date, JAKH may, after giving at least 10 days' written notice, suspend the Service until it is paid. Customer Data is not deleted during a suspension.
5.4 JAKH may change its prices with effect from a renewal by written notice at least {notice_days} days before the end of the current Subscription Term.

6. Taxes
6.1 Fees exclude VAT and other taxes. Where JAKH must charge VAT, it is added at the rate in force and shown on JAKH's tax invoice.

7. Customer Data and data protection
7.1 Customer Data belongs to the Customer. JAKH obtains no rights in it other than the right to process it to provide the Service.
7.2 JAKH processes Customer Data only to provide the Service and on the Customer's documented instructions, in line with applicable data protection law, including the UAE Federal Decree-Law No. 45 of 2021 on the Protection of Personal Data where it applies. JAKH does not sell Customer Data.
7.3 JAKH applies appropriate technical and organisational measures to protect Customer Data, including individual access control, encrypted connections to the Service, and regular backups.
7.4 JAKH notifies the Customer without undue delay after becoming aware of a security breach affecting Customer Data, and gives the information it reasonably can to help the Customer meet its own obligations.
7.5 The Customer chooses the region of the Customer Cloud, and is responsible for the lawfulness of Customer Data and for any consents it needs.

8. Acceptable use
8.1 The Customer will not, and will make sure its Users do not: use the Service unlawfully; try to gain unauthorised access to it or to any other system; interfere with its operation or security; or use it to store or send malicious code.
8.2 The Customer is responsible for its Users' use of the Service and for keeping their sign-in details confidential.

9. Software and intellectual property
9.1 JAKH ERP is built on open-source software. Its components, including JAKH's own add-ons, are licensed under the GNU Lesser General Public License version 3 or the other open-source licences stated in the software. Nothing in this Agreement restricts the rights those licences give.
9.2 Subject to section 9.1, JAKH and its licensors keep all rights in the Service, its documentation, the JAKH name and logo, and JAKH's tools and methods. The Customer receives no rights in them beyond those in this Agreement.
9.3 JAKH may use suggestions or feedback the Customer gives without obligation.

10. Confidentiality
10.1 Each party keeps the other's confidential information confidential, uses it only for this Agreement, and discloses it only to its staff and advisers who need it and are bound by similar duties, or where the law requires.
10.2 This does not apply to information that is or becomes public through no fault of the receiving party, that it already lawfully had, or that it develops independently.
10.3 These duties continue for five years after this Agreement ends, and for Customer Data for as long as JAKH holds it.

11. Warranties
11.1 Each party warrants that it has the authority to enter into this Agreement.
11.2 JAKH warrants that it provides the Service with reasonable skill and care. If it does not, JAKH will correct it within a reasonable time or, if it cannot, the Customer may end the affected Order.
11.3 Except as this Agreement states, and to the extent the law allows, the Service is provided without other warranties. JAKH does not warrant that the Service will be uninterrupted or error-free, or that it meets requirements not agreed in an Order, including country-specific tax, e-invoicing, payroll or other regulatory requirements.

12. Limitation of liability
12.1 Neither party is liable for loss of profit, revenue, business or goodwill, or for any indirect or consequential loss.
12.2 Each party's total liability under this Agreement in any 12-month period is limited to the fees paid and payable under the Orders for that period.
12.3 Nothing in this Agreement limits liability for fraud, the Customer's obligation to pay fees, or any liability that cannot be limited by law.

13. Term, renewal and termination
13.1 This Agreement applies from the date the Customer first accepts an Order and continues while any Order is in force.
13.2 Each Order runs for its Subscription Term and then renews for a further term of the same length, unless either party gives written notice of non-renewal at least {notice_days} days before the end of the current term. Notice may be given through the customer portal or by email.
13.3 Either party may end an Order by written notice if the other materially breaches this Agreement and does not remedy the breach within 30 days of being told of it, or if the other becomes insolvent or enters liquidation or a similar procedure.
13.4 Fees paid are not refundable.

14. Exit: Customer Data after an Order ends
14.1 Before an Order ends, the Customer may export its records from the Service in the formats the Service provides, such as CSV or Excel.
14.2 When an Order ends, JAKH places a complete final backup of the Customer's database and files in a storage bucket in the Customer Cloud and confirms that it can be restored. The Customer has {export_days} days to copy it; JAKH answers reasonable questions about it during that time.
14.3 After the Customer confirms receipt, or when that period ends, JAKH stops the Service, removes the servers and the copies of Customer Data it manages, and removes its own access to the Customer Cloud. The Customer Cloud, and whatever the Customer keeps in it, remain the Customer's.
14.4 An address for the Service on a JAKH domain (such as name.jakh.net) stops working when the Service ends.
14.5 Sections 7, 9, 10, 12, 14 and 15 continue after this Agreement ends.

15. General
15.1 If an Order conflicts with this Agreement, the Order prevails for that Order.
15.2 JAKH may publish a new version of this Agreement. It applies to an Order from that Order's next renewal, provided JAKH has published it in the customer portal at least {notice_days} days before the renewal.
15.3 Notices under this Agreement are given in writing, by email to the addresses each party has given or through the customer portal.
15.4 Neither party is liable for delay or failure caused by events beyond its reasonable control, including failures of the hosting provider not caused by that party.
15.5 Neither party may assign this Agreement without the other's written consent, except to a successor of its whole business.
15.6 If any provision is invalid, the rest remains in force.
15.7 This Agreement and the Orders are the entire agreement between the parties about the Service.
15.8 This Agreement is governed by the laws of {jurisdiction}. The courts of {courts} have jurisdiction over any dispute arising from it.
15.9 This Agreement is written in English. If it is translated and the versions differ, the English version prevails to the extent the law allows.`;

/** Fill {placeholders}; an unknown one stays visible rather than disappearing. */
export function fill(text, values) {
  return String(text || '').replace(/\{([a-z_]+)\}/g, (match, key) => (values[key] === undefined || values[key] === null || values[key] === '' ? match : String(values[key])));
}

const PROPOSAL_CLAUSE = {
  en: 'This quotation is an order under the proposal that both parties signed, and the proposal\u2019s terms apply to it. Where they differ, the signed proposal prevails.',
  ar: 'هذا العرض طلب بموجب المقترح الموقّع من الطرفين، وتسري عليه شروط ذلك المقترح، وفي حال التعارض يسري المقترح الموقّع.',
};
/**
 * The standard terms name the Subscription Agreement in one numbered line. Without a published agreement that
 * line is left out (or replaced by the signed proposal, when orders belong to it) and the rest is numbered again.
 */
export function orderTerms(text, { agreement = null, proposal = false, language = 'en' } = {}) {
  if (!text || agreement) return text;
  const lines = text.split('\n');
  let replaced = false;
  const kept = lines.flatMap(line => {
    if (!line.includes('{agreement_version}')) return [line];
    if (!proposal || replaced) return [];
    replaced = true;
    return [`${/^\d+\.\s/.exec(line)?.[0] || ''}${PROPOSAL_CLAUSE[language] || PROPOSAL_CLAUSE.en}`];
  });
  if (kept.length === lines.length) return kept.join('\n');
  let number = 0;
  return kept.map(line => (/^\d+\.\s/.test(line) ? line.replace(/^\d+/, () => String(number += 1)) : line)).join('\n');
}
