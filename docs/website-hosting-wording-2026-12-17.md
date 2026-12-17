# jakh.net hosting wording: before and after

17 December 2026 (owner's hosting decision; website release R32)

## Summary

Every place on jakh.net that told clients they own the server now says what the client onboarding guide recommends: the client opens a Google Cloud billing account and pays Google directly, JAKH creates and runs the server on it, server access stays with JAKH, and the client’s data stays theirs. 13 places changed, in English and Arabic. Server size, storage, speed, location, system and access requirements are unchanged.

The changes were made on the branch work/website-hosting-model-2026-12-17 and merged into `main` on 17 December 2026 with the owner's yes ("Merge and prepare now"), as website release R32 (prepared, not live until the owner runs `deploy/release/run_website_r32.sh`). See [the R32 handover](../handover/website-r32-2026-12-17/README.md).

**The Terms wording (place 11) is legal text; the owner planned a lawyer review and chose to prepare the release before it.** It adds no no-copying or licence clause, because the 13 JAKH modules are still marked LGPL-3 until the closed licence is in place.

## 1. Pricing page, hosting section

Before (heading): Your server, in your own account.

After (heading): You pay Google. JAKH runs your server.

Before: Your company opens the hosting account, owns the server and its data, and pays the provider directly, separately from the JAKH software subscription. We install JAKH on it and set up the backups. Our set-up tools are built for Google Cloud; another provider is reviewed per project.

After: Your company opens a Google Cloud billing account in its own name and pays Google directly, separately from the JAKH software subscription. JAKH creates your server on that billing account, installs JAKH, sets up the backups and runs it. You see every hosting charge in your own Google billing account. Your data stays yours: your team works with it in JAKH, can export it at any time, and receives a copy if you leave. Access to the server itself stays with JAKH.

Arabic before: خادمك، في حساب شركتك. تفتح شركتك حساب الاستضافة وتملك الخادم وبياناته، وتدفع للمزوّد مباشرة بصورة منفصلة عن اشتراك برنامج JAKH. نثبّت JAKH عليه ونُعد النسخ الاحتياطية. أدوات الإعداد لدينا مصممة لـ Google Cloud، ويُراجع أي مزوّد آخر لكل مشروع.

Arabic after: تدفع لـ Google، وتشغّل JAKH خادمك. تفتح شركتك حساب فوترة في Google Cloud باسمها وتدفع لـ Google مباشرة، بصورة منفصلة عن اشتراك برنامج JAKH. تُنشئ JAKH خادمك على حساب الفوترة هذا، وتثبّت JAKH، وتُعد النسخ الاحتياطية، وتتولى تشغيله. وترى كل رسوم الاستضافة في حساب الفوترة الخاص بشركتك لدى Google. بياناتك ملك لك: يعمل عليها فريقك في JAKH، ويمكنه تصديرها في أي وقت، وتحصل على نسخة منها إذا غادرت. ويبقى الدخول إلى الخادم نفسه لدى JAKH.

## 2. Pricing page, reference requirements (two of eight lines)

Before (Backups): A daily copy to a storage bucket in another region of your account, kept 35 days, with a restore test every month.

After (Backups): A daily copy to a storage bucket in another region, kept 35 days, with a restore test every month.

Before (Cost): Paid by your company to the provider each month; it depends on size and region. We go through it with you before you sign up.

After (Cost): Google bills your company each month; it depends on size and region. We go through it with you before you sign up.

Arabic before: نسخة يومية إلى مخزن في منطقة أخرى داخل حسابك... / تدفعها شركتك للمزوّد كل شهر...

Arabic after: نسخة يومية إلى مخزن في منطقة أخرى، تُحفظ 35 يوماً، مع اختبار استعادة شهري. / تُصدر Google فاتورتها لشركتك كل شهر، وتختلف بحسب الحجم والمنطقة. نناقشها معك قبل الاشتراك.

## 3. Pricing page FAQ: How is hosting charged?

Before: Your company holds the hosting account and pays the provider directly, not JAKH. We install JAKH on your server; the reference requirements are on this page.

After: Your company opens a Google Cloud billing account in its own name, and Google bills you directly for the server, not JAKH. JAKH creates the server on that billing account and runs it; the reference requirements are on this page.

Arabic after: تفتح شركتك حساب فوترة في Google Cloud باسمها، وتُصدر Google فاتورة الخادم لشركتك مباشرة، وليس إلى JAKH. تُنشئ JAKH الخادم على هذا الحساب وتشغّله، والمتطلبات المرجعية مذكورة في هذه الصفحة.

## 4. One shared line in five places

Used under the pricing calculator, beside the demo and contact forms, in the implementation page note, in the Terms intro and in the pricing data that search engines read.

Before: Hosting is separate: your company holds the server account and pays the provider directly.

After: Hosting is separate: Google bills your company directly for the server, and JAKH runs it.

Arabic before: الاستضافة منفصلة: تملك شركتك حساب الخادم وتدفع لمزوّد الاستضافة مباشرة.

Arabic after: الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.

## 5. Homepage and pricing teaser

Before: Hosting is separate, in your own account.

After: Hosting is separate, billed to your company by Google.

Arabic after: الاستضافة منفصلة وتُصدر Google فاتورتها لشركتك مباشرة.

The pricing page’s search description uses the same new words, except that the Arabic one leaves out مباشرة (directly) to stay within the site’s 171-character limit for search descriptions.

## 6. About page, what we will do

Before: Every app in every pack, priced only by the number of users; hosting sits in your own account, paid to the provider directly.

After: Every app in every pack, priced only by the number of users; Google bills your company directly for hosting.

Arabic after: كل التطبيقات في كل باقة، والسعر بحسب عدد المستخدمين فقط، وتُصدر Google فاتورة الاستضافة لشركتك مباشرة.

## 7. Implementation page, Choose the production setup

Before: Your company opens the hosting account and pays the provider directly; we install JAKH and set up the backups.

After: Your company opens a Google Cloud billing account and pays Google directly; JAKH creates and runs the server and sets up the backups.

The rest of the step (confirm size, location, backups, recovery and cutover) is unchanged.

## 8 and 9. UAE and Saudi readiness lists

Before (title and label): Hosting in your own account / Your server, your bill

After (title and label): Hosting: you pay Google, JAKH runs the server / Billed to you by Google

Before: Your company holds the hosting account and pays the provider directly; we install JAKH on it.

After: Google bills your company directly for hosting, and JAKH sets up and runs the server.

Arabic after: الاستضافة: تدفع لـ Google وتشغّل JAKH الخادم / فاتورة Google باسم شركتك / تُصدر Google فاتورة الاستضافة لشركتك مباشرة، وتتولى JAKH إعداد الخادم وتشغيله.

## 10. Terms page description (Arabic only)

Before: ...والاستضافة في حساب شركتك...

After: ...ومتطلبات الاستضافة المنفصلة... (matches the English description, which was already neutral)

## 11. Terms, hosting section (needs your lawyer’s review)

Before (heading): Hosting is your company’s

After (heading): Hosting: your company pays Google, JAKH runs the server

Before: Your company holds the hosting account, owns the server and its data, and pays the hosting provider directly, not JAKH. Hosting is separate from the software subscription; the reference requirements are on the pricing page.

After: Your company opens a Google Cloud billing account in its own name and pays Google directly for hosting, not JAKH. JAKH creates, runs and administers the server on that billing account, and access to the server stays with JAKH. Your company owns its data; how it is returned when the subscription ends is set out in your written agreement. Hosting is separate from the software subscription; the reference requirements are on the pricing page.

Arabic after: الاستضافة: تدفع شركتك لـ Google وتشغّل JAKH الخادم. تفتح شركتك حساب فوترة في Google Cloud باسمها وتدفع لـ Google مباشرة مقابل الاستضافة، وليس إلى JAKH. تُنشئ JAKH الخادم على حساب الفوترة هذا وتشغّله وتديره، ويبقى الدخول إلى الخادم لدى JAKH. تملك شركتك بياناتها، ويحدد الاتفاق المكتوب طريقة تسليمها عند انتهاء الاشتراك. الاستضافة منفصلة عن اشتراك البرنامج، والمتطلبات المرجعية موجودة في صفحة الأسعار.

The second paragraph (confirm location, capacity, backups, recovery and data residency) is unchanged. The data-return line points to the written agreement because the guide leaves open whether a leaving client gets a full backup or a data-only export.

## 12 and 13. Ask JAKH ready answers

Prices answer, last sentence: now the shared line from place 4.

Hosting answer, before: Your company holds the hosting account and pays the provider directly, separately from the JAKH subscription; we install JAKH on your server and set up the backups.

Hosting answer, after: Your company opens a Google Cloud billing account in its own name and Google bills you directly, separately from the JAKH subscription. JAKH creates the server on that billing account, installs JAKH, sets up the backups and runs it. Your data stays yours, and access to the server stays with JAKH.

Ask JAKH’s free-text answers are built from the site’s pages, so they follow these changes after the next release.

## Left as it was

- Server, storage, speed, location, system and access requirements.
- Privacy page note that production hosting and data arrangements are agreed per client.
- Partner terms that say commission excludes hosting.
- Links titled See pricing and hosting.

## What was checked

- Every changed file parses, and the publish check on the repository passes.
- The site’s tests were updated to the new model, and a test now fails any page that says the client owns or holds the server.
- The website builds, and all 118 site tests pass. The gateway check says the site’s release record needs updating, because the main script file gets a new name with any text change; that record is written as part of the release.
