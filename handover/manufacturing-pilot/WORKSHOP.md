# Fabrication workshop | ورشة التصنيع

Local training on synthetic data only. The pilot uses an existing project, active contract, released work breakdown structure (WBS) and approved building allocation. No customer setup is included.

للتدريب المحلي ببيانات تجريبية فقط. يلزم مشروع بعقد ساري وبند معتمد في هيكل تجزئة العمل وتوزيع معتمد للكميات على المباني.

| Step | English | العربية |
|---|---|---|
| 1 | Under Projects, open the approved building allocation. Choose **Request or open fabrication**, then **Open engineering**. Repeating the first action reopens the request. | من المشاريع افتح توزيع الكميات المعتمد واختر **طلب التصنيع أو فتح الطلب** ثم **فتح المراجعة الهندسية**. تكرار الإجراء يفتح الطلب نفسه. |
| 2 | Enter the drawing revision, panel mark and dimensions in millimetres. Select the finance-configured site consumption location and a revision-coded BOM for one lot-tracked variant with a routing. Submit engineering. | أدخل إصدار المخطط ورمز اللوح وأبعاده بالملليمتر. حدد موقع الاستهلاك الذي أعده فريق المالية وقائمة مواد بإصدار محدد ومسار تشغيل لمنتج تتبع دفعته. أرسل للمراجعة الهندسية. |
| 3 | A different authorized manager reviews the BOM and approves. A change before approval requires revision and resubmission. Open the linked production order. | يراجع مدير مخول آخر قائمة المواد ويعتمدها. أي تغيير قبل الاعتماد يستلزم التعديل وإعادة الإرسال. افتح أمر الإنتاج المرتبط. |
| 4 | Choose **Component shortages**. Price, submit, approve and release the requisition through purchasing. Confirm the order and receive the correct quantities and supplier lots. Reserve the components. | اختر **نقص المكونات**. حدد الأسعار وأرسل طلب الشراء واعتمده وأصدر أمر الشراء ثم أكده. استلم الكميات ودفعات المورد الصحيحة واحجز المكونات. |
| 5 | An independent inspector enters the component inspection reference and confirms the check. Use the native work order to enter actual time and quantity. Record the output lot. For partial work, create a backorder for the balance. | يسجل فاحص مستقل مرجع فحص المكونات ويؤكده. أدخل الوقت الفعلي والكمية في أمر العمل وسجل دفعة الإنتاج. عند الإنتاج الجزئي أنشئ أمراً متبقياً للرصيد. |
| 6 | After all quantities are complete, enter inspection evidence and release the batch. A failed batch stays on hold. Do not use a supplier receipt to release manufactured output. | بعد إتمام الكمية سجل مرجع الفحص وأفرج عن الدفعة. تبقى الدفعة غير المطابقة موقوفة. لا تستخدم إيصال مورد للإفراج عن إنتاج المصنع. |
| 7 | Open **Site demands**. Review, approve and issue each allocation from the correct lot. Record the site inspection and have a different receiver accept. Handle unused items through an evidenced material return. | افتح **طلبات الموقع**. راجع كل كمية مخصصة واعتمدها واصرفها من الدفعة الصحيحة. سجل فحص الموقع وأكد الاستلام بواسطة شخص آخر. أعد المواد غير المستخدمة من خلال مرتجع موثق. |
| 8 | Reconcile project actuals to the posted journal lines. Certification and customer billing remain separate. | طابق التكلفة الفعلية للمشروع مع بنود القيود المرحلة. تظل المستخلصات وفواتير العميل إجراءات مستقلة. |

### Synthetic example | مثال تجريبي

The stage chart sums panel area for the visible releases. Width × height × allocated quantity ÷ 1,000,000 gives square metres. Ten 1,000 × 2,000 mm panels cover 20 m². This measures requested area, not installed area. The graph has no automatic date cutoff.

يجمع الرسم البياني مساحة الألواح المطلوبة حسب المرحلة للسجلات المعروضة دون حد زمني تلقائي. المساحة بالمتر المربع تساوي العرض × الارتفاع × الكمية ÷ ١٬٠٠٠٬٠٠٠. مساحة عشرة ألواح بأبعاد ١٠٠٠ × ٢٠٠٠ مم هي ٢٠ م². لا تعني هذه المساحة اكتمال التركيب.

| AED / درهم | Basis / الأساس | Total / الإجمالي |
|---|---|---:|
| Profiles / قطاعات | 20 × 30 | 600 |
| Fittings / ملحقات | 10 × 10 | 100 |
| Work centre / مركز العمل | 120 min ÷ 60 × 100 | 200 |
| Overhead / تكاليف غير مباشرة | 10 × 10 | 100 |
| Batch / الدفعة | 10 × 100 | 1,000 |

These rates belong only to the synthetic example. Never charge the same labour through payroll a second time. No engineering acceptance criteria are supplied.

الأسعار للمثال التجريبي فقط. لا تحمل تكلفة العمالة نفسها مرة أخرى عبر الرواتب. لا يتضمن المثال حدود قبول هندسية.

## Release controls | ضوابط الإفراج

| English | العربية |
|---|---|
| Choose a current approved drawing issued for construction with an attachment. Enter a section, mix, finish or system. For steel enter unit mass in kg. For precast and joinery enter thickness in mm. Reference the workshop record before releasing any non-aluminium lot. | اختر النسخة المعتمدة الحالية من مخطط صادر للتنفيذ مع مرفق. أدخل القطاع أو الخلطة أو التشطيب أو النظام. أدخل وزن القطعة بالكيلوغرام للصلب والسماكة بالملليمتر للخرسانة مسبقة الصب والنجارة. سجّل مرجع الورشة قبل الإفراج عن أي دفعة غير الألمنيوم. |
| After approval, the order keeps its approved quantity and components. Buying, component inspection and completion stop if either was changed. Request an engineering change for a substitute. Estimating and sales roles can read orders and cannot edit them. | بعد الاعتماد يحتفظ أمر الإنتاج بالكمية والمكونات المعتمدة. يتوقف الشراء وفحص المكونات وإتمام الإنتاج إذا تغيّر أي منها. اطلب تغييرًا هندسيًا لاستخدام بديل. يمكن لأدوار التسعير والمبيعات الاطلاع على الأوامر دون تعديلها. |
| Open **Production and cost** and use **Plan operations** as an authorized production manager. Check the scheduled finish, unscheduled operations, conflicts and shortages. Open planned hours include the full planned duration of every unfinished, uncancelled operation. | افتح **الإنتاج والتكلفة** واختر **جدولة العمليات** بصلاحية مدير إنتاج مخول. راجع تاريخ الانتهاء والعمليات غير المجدولة والتعارضات والنواقص. تشمل الساعات المخططة كامل مدة العمليات غير المكتملة وغير الملغاة. |
| For separate dispositions, finish separate lots of 8, 1 and 1. Inspect each lot. Release eight, hold two, record rework and corrective evidence for one and reject the other. Only the nine cleared units can move. Rejection blocks full site release until an approved replacement passes. The rejected unit stays on hold until its scrap is approved. | عند اختلاف قرارات الفحص أكمل ثلاث دفعات منفصلة من ٨ و١ و١. افحص كل دفعة. أفرج عن ثماني وحدات وأوقف وحدتين. سجّل إعادة العمل وإثبات التصحيح لإحداهما وارفض الأخرى. يمكن نقل الوحدات التسع المفرج عنها فقط. يمنع الرفض الإفراج الكامل للموقع حتى تجتاز وحدة بديلة معتمدة الفحص. تبقى الوحدة المرفوضة موقوفة حتى اعتماد إتلافها. |
| Record installation against each completed site issue with a reference. A separate receiver verifies the net quantity and signs. If a return changes the issue, reconcile before acceptance. | سجّل التركيب ومرجع الفحص لكل عملية صرف مكتملة للموقع. يتحقق مستلم مستقل من صافي الكمية ويعتمد الاستلام. عند تسجيل مرتجع، طابق الكميات قبل الاعتماد. |
| The report covers the entire release, including backorders. Released yield equals cleared units divided by finished units × 100. A zero denominator displays zero. Pending inspection includes unfinished demand. Net site cost sums signed project actuals from completed issue and return moves. Compare with the linked journal balance. | يغطي التقرير كامل إذن التصنيع بما فيه الأوامر المتبقية. نسبة الإفراج تساوي الكمية المفرج عنها مقسومة على الكمية المنتجة × ١٠٠ وتظهر صفراً إذا لم يبدأ الإنتاج. تشمل الكمية بانتظار الفحص الطلب غير المكتمل. صافي تكلفة الموقع هو مجموع التكاليف الفعلية بإشاراتها لحركات الصرف والإرجاع المكتملة. طابقه مع رصيد بنود اليومية المرتبطة. |
| Use **Print → Fabrication trace**. Check the component heat, output lot, inspection evidence, installation locations and acceptance. A trace report is not a payment certificate. | اختر **طباعة ← تتبع التصنيع**. تحقق من رقم صهرة المكونات ودفعة المنتج وإثبات الفحص ومواقع التركيب والاستلام. تقرير التتبع لا يُعد مستخلصاً مالياً. |

### Cost check | فحص التكلفة

For the WIP test, record two hours of labour at AED 100 and two hours of machine time at AED 50. Do not add the BOM surcharge in this variant. A manual price change coinciding with completion can distort average cost. Check the effective time and retry only after it has passed. Never backdate the posting to bypass a hold.

لاختبار الإنتاج تحت التشغيل سجّل ساعتين للعمل بسعر ١٠٠ درهم للساعة وساعتين للآلة بسعر ٥٠ درهماً للساعة. لا تضف رسوماً إضافية لقائمة المواد في هذه الحالة. قد يؤثر تعديل السعر يدوياً بالتزامن مع الإتمام على متوسط التكلفة. تحقق من وقت السريان وأعد المحاولة بعد انقضائه فقط. لا تؤرخ القيد بأثر رجعي لتجاوز الإيقاف.

## Precast inspection and rejected units

Record the mix batch, mould, casting and curing completion times, strength-test reference and lifting clearance. Match the evidence to the approved drawing and lot. A reference identifies a record. It cannot prove the strength or safety of an element. The responsible engineer must assess the underlying results against the approved specification. Keep the lot on hold if anything is missing. Test the lot decision and the whole-batch action separately.

For the synthetic 8 + 1 + 1 example, clear eight, document rework and reinspection of one, and reject the last lot with an NCR. Confirm that nine move and one stays on hold. Rejection alone must create no transfer, journal, credit or project charge. Keep the rejected unit for authorized disposition and finance review.

If the drawing or the mix changes, submit a change request and have another manager review it. This works before or after buying and casting. See **Request change** in the section on revisions below.

## فحص الخرسانة مسبقة الصب والوحدات المرفوضة

سجّل رقم خلطة الخرسانة ومرجع القالب ووقت الصب ووقت انتهاء المعالجة ومرجع اختبار المقاومة وتصريح الرفع. طابق المستندات مع الرسم المعتمد والدفعة. رقم المرجع وحده لا يثبت مقاومة العنصر أو سلامته. على المهندس المسؤول تقييم النتائج وفق المواصفات المعتمدة. أبقِ الدفعة قيد الحجز عند نقص أي مستند. اختبر قرار الإفراج عن دفعة التتبع والإفراج عن كامل الإنتاج كلًّا على حدة.

في المثال التجريبي، أفرج عن ثماني وحدات ووثّق إصلاح وحدة وإعادة فحصها وارفض الوحدة الأخيرة مع تسجيل تقرير عدم المطابقة. تأكد من انتقال تسع وحدات وبقاء واحدة قيد الحجز. لا يترتب على الرفض وحده أي نقل أو قيد محاسبي أو رصيد دائن أو تكلفة على المشروع. احتفظ بالوحدة المرفوضة لحين اعتماد طريقة التصرف فيها ومراجعتها ماليًا.

إذا تغيّر المخطط أو الخلطة فقدّم طلب تغيير ليراجعه مدير آخر. يصلح ذلك قبل الشراء والصب أو بعدهما. راجع **طلب تغيير** في قسم الإصدارات أدناه.

## Trace an affected lot

1. In Fabrication releases, type HEAT-1 and select **Consumed lot number**. Enter the exact identifier. Check the company, project and product on each result. The same lot name can exist for more than one product.
2. Open the release and review the completed component movements. A reservation alone does not appear in the consumed-lot search. Follow the production orders and check all finished lots. A shared order identifies potentially affected output. It does not prove the exact material in each piece.
3. Search PANEL-1 under **Finished lot number** and then **Installed lot number**. Check each installation record, quantity, site location and inspection reference. To work backwards, search by **Installation location** and inspect input movements.
4. Escalate affected stock and locations for a controlled hold. A search neither blocks stock nor reverses a posting. An empty result can reflect limited permissions, missing evidence or different identifiers. Ask an authorized reviewer to confirm the scope.
5. **Finish after required date** compares active scheduled finishes in the work centre's time zone with the required date. Review unscheduled operations separately. **Overdue at site** applies after the required date passes without site acceptance. Transport time is excluded from the forecast.

## تتبّع الدفعة المتأثرة

1. في أذونات التصنيع، اكتب HEAT-1 واختر **رقم دفعة المواد المستهلكة**. أدخل الرقم مطابقًا للسجل وراجع الشركة والمشروع والمنتج لكل نتيجة، فقد يتكرر الرقم بين منتجات مختلفة.
2. افتح الإذن وراجع حركات المكونات المنجزة. حجز المواد وحده لا يُعد استهلاكًا. تتبّع أوامر الإنتاج وراجع جميع دفعات المنتج التام. يحدّد الأمر المشترك المنتجات المحتمل تأثرها، ولا يثبت المواد الداخلة في كل قطعة على حدة.
3. ابحث عن PANEL-1 باستخدام **رقم دفعة الإنتاج التام** ثم **رقم الدفعة المركّبة**. راجع الكمية وموقع التركيب ومرجع الفحص في كل سجل. للتتبّع العكسي، ابحث باستخدام **موقع التركيب** ثم راجع حركات المكونات.
4. أبلغ المسؤول عن المخزون والمواقع المتأثرة لاتخاذ قرار الحجز. البحث وحده لا يحجز المخزون ولا يعكس القيود. قد يكون غياب النتائج بسبب الصلاحيات أو نقص المستندات أو اختلاف الأرقام. اطلب من المسؤول المخوّل التحقق من النطاق.
5. يقارن مؤشر **انتهاء الإنتاج بعد الموعد المطلوب** نهاية العمليات المجدولة بالتاريخ المطلوب وفق توقيت مركز العمل. راجع العمليات غير المجدولة بصورة مستقلة. يظهر **تأخر الاستلام في الموقع** عند تجاوز التاريخ المطلوب دون اعتماد الاستلام. لا يشمل التوقع مدة النقل.

## Stop dispatch after release

1. Open the affected release. Confirm the company, project, drawing and finished lots. **Place recall hold** applies to every output lot linked to this release. Repeat for each affected release. A lot search alone makes no changes.
2. As the authorized quality reviewer, enter the incident or NCR reference and confirm. Check the red warning on the release. Use the **Recall hold** filter to review open cases. Keep the warehouse and site teams informed through the approved incident process.
3. Check existing reservations. They remain visible, but the held goods cannot complete dispatch. Use installation history to identify goods already at site. Arrange any physical isolation, inspection or recovery separately. The hold preserves prior acceptance and accounting.
4. After investigation, a different authorized manager must open **Lift recall hold**, enter a new clearance reference and confirm. Reopen the batch if its decision changed. Verify clearance before retrying the movement. Do not treat a cleared hold as a new engineering certificate.

## إيقاف الصرف بعد الإفراج

1. افتح إذن التصنيع وتحقّق من الشركة والمشروع والرسم ودفعات الإنتاج التام. يشمل إجراء **حجز الدفعة للاستدعاء** جميع دفعات الإنتاج المرتبطة بهذا الإذن. كرّر الإجراء لكل إذن متأثر. البحث وحده لا يفرض الحجز.
2. بصفتك مسؤول الجودة المخوّل، أدخل مرجع البلاغ أو تقرير عدم المطابقة وأكّد القرار. تحقّق من ظهور التنبيه الأحمر. استخدم مرشّح **حجز للاستدعاء** لمراجعة الحالات المفتوحة. أبلغ المستودع والموقع وفق الإجراء المعتمد.
3. راجع الحجوزات السابقة. تظل ظاهرة، لكن لا يمكن إتمام صرف المواد المحجوزة للاستدعاء. راجع سجل التركيب لتحديد ما وصل إلى الموقع. نسّق العزل الميداني أو الفحص أو الاسترجاع بصورة مستقلة. يبقى اعتماد الاستلام السابق والقيود المحاسبية دون تغيير.
4. بعد التحقيق، يختار مدير آخر مخوّل **رفع حجز الاستدعاء** ويُدخل مرجعًا جديدًا لاعتماد رفع الحجز. إذا تغيّر القرار فأعد فتح الإذن. تحقّق من رفع الحجز قبل إعادة محاولة الصرف. رفع الحجز لا يمنح شهادة هندسية جديدة.

## Make one batch for two BOQ items

1. Open the approved building allocation for P10 and create its request for six panels. Create the P04 request for four. Both must describe the same fabrication specification and use the same company, contract, project, WBS and unit.
2. Open engineering from P10. In **Additional requests**, select P04. Check that **Batch quantity** is 10. Opening P04 now returns to the same batch. Confirm the drawing and material specification against both BOQ items before submitting. The system cannot infer technical equivalence from a description.
3. Set revision dates when the design is time-limited. Review may start early. Approval must fall within the dates, including the final day, in the company time zone. To replace a superseded BOM, copy it to a new revision and review the new dates.
4. With 16 profiles available against 20 required, the single requisition requests four profiles. In this example the two request lines each receive two whole profiles. Review the allocation with purchasing. Measured quantities use the product precision.
5. At East, verify two separate issues and installation records. Match the BOQ codes as well as the location. Finance should see P10 at AED 600 and P04 at AED 400 in both the project entries and journal balances. Do not post these report totals again.

## تصنيع دفعة واحدة لبندين من جدول الكميات

1. افتح التوزيع المعتمد للبند P10 وأنشئ طلب ست لوحات، ثم أنشئ طلب أربع لوحات للبند P04. تحقّق من تطابق مواصفات التصنيع والشركة والعقد والمشروع وبند هيكل تقسيم العمل ووحدة القياس.
2. افتح المراجعة الهندسية من P10. اختر P04 في **طلبات إضافية** وتحقّق من أن **كمية الدفعة** تساوي 10. عند فتح P04 ستعود إلى الدفعة نفسها. راجع الرسم ومواصفات المواد للبندين قبل الإرسال. لا يمكن استنتاج التكافؤ الفني من الوصف وحده.
3. حدّد فترة السريان إذا كان التصميم مقيّدًا بمدة. يمكن بدء المراجعة مبكرًا، ويجب أن يتم الاعتماد خلال فترة السريان بما فيها اليوم الأخير حسب توقيت الشركة. عند استبدال قائمة المواد، انسخها إلى مراجعة جديدة وراجع تواريخها.
4. إذا توفّر 16 قطاعًا من أصل 20، فسيُطلب شراء أربعة قطاعات في طلب واحد. في هذا المثال يُخصّص قطاعان كاملان لكل بند. راجع التوزيع مع المشتريات. تُراعى دقة القياس المعتمدة للكميات المقاسة.
5. في الموقع الشرقي، تحقّق من وجود عمليتي صرف وسجلّي تركيب منفصلين. طابق رمز البند والموقع معًا. يراجع الفريق المالي مبلغ 600 درهم للبند P10 و400 درهم للبند P04 في تكاليف المشروع وأرصدة القيود. لا تُرحّل إجماليات التقرير مرة أخرى.

## Recover usable steel

1. Before approval, add one lot-tracked by-product in millimetres to the metal BOM. Use zero cost share and a zero-valued product for this training exercise only.
2. Record 20,000 mm of stock, 18,000 mm of parts and 200 mm of cutting loss. The remaining 1,800 mm must agree with the production receipts. At 180 mm per unit, record 1,080 mm for six and 720 mm for four against REM-01.
3. Check **Recovered stock (mm)** and the lot before release. If the quantity differs, verify the cutting record and the physical measurement. Never adjust the evidence to force a match. A recall also blocks reservation of recovered stock.

## استرداد بواقي الصلب القابلة للاستخدام

1. قبل الاعتماد أضف إلى قائمة مواد المعدن منتجًا ثانويًا واحدًا متتبّعًا بالدفعات ووحدة قياسه المليمتر. استخدم صنفًا بقيمة صفرية ودون حصة من التكلفة لهذا التدريب فقط.
2. سجّل ٢٠٬٠٠٠ مم من الخام و١٨٬٠٠٠ مم للأجزاء و٢٠٠ مم فاقدًا للقطع. يجب أن تطابق البواقي البالغة ١٬٨٠٠ مم كميات الاستلام من الإنتاج. عند استرداد ١٨٠ مم للوحدة سجّل ١٬٠٨٠ مم لست وحدات و٧٢٠ مم لأربع وحدات في الدفعة REM-01.
3. راجع **المخزون المسترد (مم)** ورقم الدفعة قبل الإفراج. عند وجود فرق راجع سجل القطع والقياس الفعلي. لا تغيّر المستندات لفرض التطابق. يمنع حجز الاستدعاء أيضًا تخصيص البواقي للاستخدام.

## Reschedule before work starts

1. In **Production and cost**, review **Starts during downtime** after a work centre shutdown is added. Check the affected start times and the remaining hours.
2. Before any work starts, an authorized manager can choose **Resolve scheduling conflicts**. Refresh and confirm the new finish time against the required date. If work has begun, record the interruption under **Work centre stoppages**, described below.

## إعادة الجدولة قبل بدء العمل

1. في **الإنتاج والتكلفة** راجع **عمليات تبدأ أثناء التوقف** بعد تسجيل توقف مركز العمل. تحقّق من أوقات البدء المتأثرة والساعات المتبقية.
2. قبل بدء أي عمل يمكن للمدير المخوّل اختيار **معالجة تعارضات الجدول**. حدّث الصفحة وقارن موعد الانتهاء الجديد بالموعد المطلوب. إذا بدأ التنفيذ فسجّل الانقطاع في **توقفات مراكز العمل** كما هو موضح أدناه.

## Reconcile a component shortage

1. Finance can open **Purchase entries**. For four profiles at AED 30, approved purchases and the amount awaiting receipt both start at AED 120. Net receipts start at zero.
2. Receive the four profiles. Net receipts become AED 120 and the amount awaiting receipt falls to zero. The original approval stays visible. Check each requisition line separately. Site cost stays at zero until issue.

## مطابقة مشتريات المكونات الناقصة

1. يمكن لفريق المالية فتح **قيود المشتريات**. عند شراء أربعة قطاعات بسعر ٣٠ درهمًا للقطاع تبلغ المشتريات المعتمدة والقيمة بانتظار الاستلام ١٢٠ درهمًا لكل منهما. يبدأ صافي الاستلامات من الصفر.
2. بعد استلام القطاعات الأربعة يصبح صافي الاستلامات ١٢٠ درهمًا والقيمة بانتظار الاستلام صفرًا. يبقى الاعتماد الأصلي ظاهرًا. راجع كل بند طلب على حدة. تظل تكلفة الموقع صفرًا حتى الصرف.

## Who does what | المهام حسب المسمى الوظيفي

| English | العربية |
|---|---|
| Give access only through **Manage Employee Access** with a designation the ERP already has. The fabrication addon adds two: **Production Manager** and **Production Operator**. A job title alone grants nothing. | امنح الصلاحيات من **إدارة صلاحيات المستخدم** فقط باختيار مسمى موجود في النظام. تضيف وحدة التصنيع مسميين هما **مدير الإنتاج** و**مشغّل الإنتاج**. المسمى الوظيفي وحده لا يمنح أي صلاحية. |
| The Production Manager prepares engineering, plans operations, completes orders and records scrap and waste. The Production Operator starts and finishes work orders. | يُعد مدير الإنتاج المراجعة الهندسية ويجدول العمليات ويُكمل الأوامر ويسجل الإتلاف والمخلفات. يبدأ مشغّل الإنتاج أوامر العمل وينهيها. |
| The Construction Director approves engineering, replacements and site demands. The Quality & HSE Officer inspects components and lots, releases batches, places recall holds and closes waste transfers. | يعتمد مدير الإنشاءات المراجعة الهندسية وعمليات الاستبدال وطلبات الموقع. يفحص مسؤول الجودة والصحة والسلامة والبيئة المكونات والدفعات ويفرج عن الإنتاج ويحجز الدفعات للاستدعاء ويغلق عمليات نقل المخلفات. |
| The Storekeeper issues material and can record scrap and waste. The Accountant decides scrap that has a stock value. The Project Manager records installation and accepts at site. The Read-only Auditor sees status and cost and changes nothing. | يصرف أمين المخزن المواد ويمكنه تسجيل الإتلاف والمخلفات. يقرر المحاسب إتلاف المخزون الذي له قيمة. يسجل مدير المشروع التركيب ويعتمد الاستلام في الموقع. يطّلع المدقق على الحالة والتكلفة دون أي تعديل. |
| Whoever creates or submits engineering cannot approve or inspect that batch. If a director corrects a colleague's draft and submits it, another director approves. | من ينشئ المراجعة الهندسية أو يرسلها لا يعتمد الدفعة ولا يفحصها. إذا عدّل مدير مسودة زميله وأرسلها فيعتمدها مدير آخر. |

## Replace a rejected or damaged unit

1. Open the batch. A warning shows **Units to replace** after a lot is rejected or a good unit is scrapped. Choose **Replace units** and select the rejection or the scrap record. The quantity is fixed by that record.
2. A different manager chooses **Approve replacement**. This creates one new production order on the same approved revision. Approving twice cannot create a second order.
3. The replacement needs its own component inspection, workshop evidence and a new output lot. The earlier lot keeps its rejection and never becomes available again.
4. The batch can be completed only when the full approved quantity has passed. A replacement that is also rejected needs a new approved replacement.

## استبدال وحدة مرفوضة أو تالفة

1. افتح الإذن. يظهر تنبيه **الوحدات المطلوب استبدالها** بعد رفض دفعة أو إتلاف وحدة سليمة. اختر **استبدال الوحدات** وحدد قرار الرفض أو سجل الإتلاف. يحدد هذا السجل الكمية ولا يمكن تغييرها.
2. يختار مدير آخر **اعتماد الاستبدال** فيُنشأ أمر إنتاج واحد جديد على الإصدار المعتمد نفسه. تكرار الاعتماد لا ينشئ أمرًا ثانيًا.
3. تحتاج الوحدة البديلة إلى فحص مكونات ومستندات ورشة ودفعة إنتاج جديدة خاصة بها. تحتفظ الدفعة السابقة بقرار الرفض ولا تعود متاحة للاستخدام.
4. لا تكتمل الدفعة إلا بعد اجتياز كامل الكمية المعتمدة. إذا رُفضت الوحدة البديلة أيضًا فيلزم اعتماد استبدال جديد.

## Record scrap

1. In the batch choose **Record scrap**. Select a rejected unit, a finished unit, a component or an offcut. Enter the exact lot, quantity, cause and what happened. Only Quality or a manager can request scrap of a rejected unit or a recalled batch.
2. A different person decides. Stock with a value goes to Finance, who selects **Cost borne by** Project or Company and chooses **Scrap and post cost**. Stock with no value needs any second authorised person.
3. Check the result in the synthetic example. Scrapping one panel worth AED 100 creates one stock movement, one balanced journal entry and, when the project bears it, one project cost entry of AED 100. A refused request changes nothing.
4. When a component is scrapped, the earlier component inspection no longer applies. Reserve the remaining stock and inspect again. If none is left, choose **Buy the component again** on the approved scrap record. It opens one purchase request for the missing quantity.
5. Compare **Scrap against need (%)** with **Planned allowance (%)** from the BOM. The mark for scrap above the allowance asks for a review. It does not block work or decide who pays.

## تسجيل الإتلاف

1. من الإذن اختر **تسجيل إتلاف**. حدد وحدة مرفوضة أو وحدة مكتملة أو مكوّنًا أو بقايا قص، وأدخل الدفعة والكمية والسبب وما حدث بدقة. لا يطلب إتلاف وحدة مرفوضة أو دفعة قيد الاستدعاء إلا مسؤول الجودة أو المدير.
2. يتخذ القرار شخص آخر. يُحال المخزون الذي له قيمة إلى المالية لتحديد من **تتحمل التكلفة**: المشروع أو الشركة، ثم اختيار **إتلاف وترحيل التكلفة**. أما المخزون دون قيمة فيكفيه شخص ثانٍ مخوّل.
3. راجع النتيجة في المثال التجريبي. إتلاف لوح قيمته ١٠٠ درهم ينشئ حركة مخزون واحدة وقيدًا متوازنًا واحدًا، وقيد تكلفة واحدًا على المشروع بقيمة ١٠٠ درهم إذا تحمّلها المشروع. رفض الطلب لا يغيّر شيئًا.
4. عند إتلاف مكوّن لا يعود فحص المكونات السابق ساريًا. احجز الكمية المتبقية وأعد الفحص. إذا لم تبقَ كمية فاختر **إعادة شراء المكوّن** من سجل الإتلاف المعتمد لإنشاء طلب شراء واحد بالكمية الناقصة.
5. قارن **الإتلاف نسبةً إلى الاحتياج (%)** مع **النسبة المخططة (%)** في قائمة المواد. تعني علامة التجاوز أن الأمر يحتاج إلى مراجعة، ولا توقف العمل ولا تحدد من يتحمل التكلفة.

## Reuse offcuts before buying

1. Open **Scrap and waste → Reusable offcuts**. Search by product or lot and compare **Length in stock** with **Reserved**. Offcuts from a batch that is still on hold cannot be issued.
2. Agree the use with the responsible engineer. The list shows length and lot. It does not confirm that the grade, coating or condition suits another member.
3. Record an offcut that is too short as scrap, with the cause **Offcut too small to reuse**. Do not adjust the stock count instead.

## إعادة استخدام بقايا القص قبل الشراء

1. افتح **الإتلاف والمخلفات ← بقايا القص القابلة لإعادة الاستخدام**. ابحث بالمنتج أو الدفعة وقارن **الطول المتوفر في المخزون** بالكمية المحجوزة. لا يمكن صرف بقايا دفعة ما زالت قيد الحجز.
2. اتفق مع المهندس المسؤول على الاستخدام. تعرض القائمة الطول والدفعة ولا تؤكد ملاءمة الرتبة أو الطلاء أو الحالة لعنصر آخر.
3. سجّل القطعة القصيرة جدًا إتلافًا بسبب **بقايا قص أصغر من أن يعاد استخدامها**. لا تعدّل جرد المخزون بدلًا من ذلك.

## Send waste off site

1. Open **Scrap and waste → Waste transfers**. Enter the waste type, where it goes, net weight, carrier and transfer note number. Link the approved scrap records it contains. A scrap record can leave only once.
2. At handover choose **Confirm collection**. The same carrier and transfer note number cannot be used twice.
3. Attach the signed note or weighbridge ticket. A different Quality officer checks it and chooses **Check and close**. The files are then fixed: nobody can change, replace or delete them.
4. Finance can link the posted sale line or haulage bill line. The transfer itself posts no accounting and each line can be linked once. **Kept out of landfill (kg)** adds the weight reused, recycled, sold or returned.
5. The record holds what the documents say. It does not confirm that a permit is valid or that disposal met local rules. Ask the responsible officer to verify both.

## نقل المخلفات خارج الموقع

1. افتح **الإتلاف والمخلفات ← عمليات نقل المخلفات**. أدخل نوع المخلفات ووجهتها والوزن الصافي والناقل ورقم سند النقل. اربط سجلات الإتلاف المعتمدة التي تتضمنها. لا يخرج سجل الإتلاف إلا مرة واحدة.
2. عند التسليم اختر **تأكيد الاستلام**. لا يمكن استخدام رقم سند النقل نفسه مرتين مع الناقل نفسه.
3. أرفق السند الموقّع أو تذكرة الميزان. يراجعها مسؤول جودة آخر ويختار **تحقق وإغلاق**. بعد ذلك تُقفل الملفات، فلا يمكن تعديلها أو استبدالها أو حذفها.
4. يمكن للمالية ربط بند البيع أو بند فاتورة النقل بعد ترحيله. لا ينشئ النقل نفسه أي قيد محاسبي، ويُربط كل بند مرة واحدة. يجمع حقل **المحوّل عن المكب (كجم)** وزن ما أُعيد استخدامه أو تدويره أو بيعه أو إرجاعه.
5. يحفظ السجل ما ورد في المستندات فقط، ولا يؤكد سريان التصريح أو استيفاء متطلبات التخلص المحلية. اطلب من المسؤول المختص التحقق منهما.

## Change a revision after buying or production starts

1. Open the batch and enter **Reason for change**. If units already exist, set **Units already built** to **Keep as built** or **Must be replaced**. Choose **Request change**. Running clocks stop at once.
2. A different manager chooses **Approve change and cancel order** or **Reject change**. Finished units keep the drawing, materials, limits and evidence they were made to. Only the quantity not yet made is cancelled.
3. Correct the drawing or the bill of materials and submit engineering again. After approval a new order covers the remaining quantity only. Hours already worked stay in the batch cost.
4. Material already on order stays with the batch under **Earlier requisitions**. Nothing is cancelled at the supplier. Buying again covers only what is still missing.
5. Units marked **Must be replaced** cannot pass inspection. Reject them, then replace them. A unit that has already passed is recorded as scrap instead. **Revision history** shows each closed revision, its approvers and its quantity.

## تغيير الإصدار بعد بدء الشراء أو الإنتاج

1. افتح الإذن واكتب **سبب التغيير**. إذا وُجدت وحدات مصنّعة فاضبط **الوحدات المصنّعة بالفعل** على **الإبقاء كما صُنعت** أو **يجب استبدالها**. اختر **طلب تغيير** فتتوقف ساعات العمل الجارية فورًا.
2. يختار مدير آخر **اعتماد التغيير وإلغاء الأمر** أو **رفض التغيير**. تحتفظ الوحدات المنجزة بالمخطط والمواد والحدود والأدلة التي صُنعت وفقها. لا يُلغى إلا ما لم يُصنع بعد.
3. صحّح المخطط أو قائمة المواد وأعد الإرسال للمراجعة الهندسية. بعد الاعتماد يغطي أمر جديد الكمية المتبقية فقط. تبقى الساعات المنفذة ضمن تكلفة الدفعة.
4. تبقى المواد المطلوبة سابقًا مع الدفعة ضمن **طلبات شراء سابقة**. لا يُلغى أي شيء لدى المورد. يغطي الشراء الجديد ما زال ناقصًا فقط.
5. لا تجتاز الوحدات المعلّمة **يجب استبدالها** الفحص. ارفضها ثم استبدلها. أما الوحدة التي اجتازت الفحص فتُسجّل إتلافًا. يعرض **سجل الإصدارات** كل إصدار مغلق ومعتمديه وكميته.

## Make part of a request

1. In a draft batch choose **Plan part of a request**. The **Quantity by location** page lists each building with its approved quantity and what other batches have planned. Enter whole units for this batch.
2. After that batch is submitted, open the fabrication request and choose **Plan remaining quantity**. The new batch starts with exactly what is left. All batches together can never exceed the approved quantity.
3. Each batch has its own order, inspection, site issue, cost and acceptance. To change only the quantity of an approved batch, use a change request on that batch.

## تصنيع جزء من الطلب

1. في دفعة قيد الإعداد اختر **تخطيط جزء من الطلب**. تعرض صفحة **الكمية حسب الموقع** كل مبنى وكميته المعتمدة وما خططته الدفعات الأخرى. أدخل وحدات كاملة لهذه الدفعة.
2. بعد إرسال تلك الدفعة افتح طلب التصنيع واختر **تخطيط الكمية المتبقية**. تبدأ الدفعة الجديدة بما تبقى بالضبط. لا يتجاوز مجموع الدفعات الكمية المعتمدة أبدًا.
3. لكل دفعة أمرها وفحصها وصرفها للموقع وتكلفتها واستلامها. لتغيير كمية دفعة معتمدة فقط استخدم طلب تغيير على تلك الدفعة.

## Make sub-assemblies and use alternates

1. On the bill of materials, fill **Made in the batch from** for a component that the workshop makes, such as a reinforcement cage. Leave it empty for bought items. List permitted substitutes under **Approved alternates** with their ratio and approval reference. Both are part of the approved engineering.
2. After approval, choose **Start missing sub-assemblies**. Each one gets its own order, component inspection and lot. Choosing it again starts nothing twice. Finish the sub-assemblies before the main units.
3. Before the component inspection, choose **Use an alternate**. Select the approved alternate, the quantity replaced and the reason. **Undo** returns to the standard component. An item that is not on the approved list needs a change request.
4. The workshop record must still match exactly: the standard part, the alternate and any sub-assembly together equal the approved need.

## تصنيع التجميعات الفرعية واستخدام البدائل

1. في قائمة المواد املأ **يُصنع ضمن الدفعة من** للمكوّن الذي تصنعه الورشة مثل قفص التسليح. اتركه فارغًا للأصناف المشتراة. أدرج البدائل المسموحة ضمن **البدائل المعتمدة** مع نسبتها ومرجع اعتمادها. كلاهما جزء من الهندسة المعتمدة.
2. بعد الاعتماد اختر **بدء التجميعات الفرعية الناقصة**. لكل تجميع أمره وفحص مكوناته ودفعته. تكرار الاختيار لا ينشئ شيئًا مرتين. أكمل التجميعات الفرعية قبل الوحدات الرئيسية.
3. قبل فحص المكونات اختر **استخدام بديل**. حدد البديل المعتمد والكمية المستبدلة والسبب. يعيد **تراجع** المكوّن الأساسي. يحتاج الصنف غير المدرج في القائمة المعتمدة إلى طلب تغيير.
4. يجب أن يبقى سجل الورشة مطابقًا تمامًا: مجموع المكوّن الأساسي والبديل والتجميعات الفرعية يساوي الاحتياج المعتمد.

## Plan capacity and record a stoppage

1. Set the shifts of each work centre in its working hours. Choose **Plan operations** on the batch. Sub-assemblies are placed first, then the units that use them.
2. Open **Workshop → Workshop capacity** for the weekly load. Compare **Planned hours** with **Free hours**. **Over capacity** marks a week with more work than time. **Hours without a slot** still need planning.
3. When a machine or mould stops, add a record under **Workshop → Work centre stoppages** with the reason, what happened and **Expected back**. Running clocks stop and no work can start there. Enter a later time if the repair takes longer.
4. Choose **Move affected work**. Operations that lost their slot move to the next clear time, and the steps after them follow. Hours already worked stay. Choose **Back at work** when the machine is ready.

## تخطيط الطاقة وتسجيل التوقف

1. حدد ورديات كل مركز عمل في ساعات عمله. اختر **جدولة العمليات** في الدفعة. تُجدول التجميعات الفرعية أولًا ثم الوحدات التي تستخدمها.
2. افتح **الورشة ← طاقة الورشة** لمعرفة التحميل الأسبوعي. قارن **الساعات المخططة** مع **الساعات المتاحة**. يدل **محجوز فوق الطاقة** على أسبوع يزيد عمله على وقته. تحتاج **ساعات بلا موعد** إلى جدولة.
3. عند توقف آلة أو قالب أضف سجلًا في **الورشة ← توقفات مراكز العمل** بالسبب وما حدث و**الموعد المتوقع للاستئناف**. تتوقف الساعات الجارية ولا يبدأ أي عمل هناك. أدخل موعدًا لاحقًا إذا طال الإصلاح.
4. اختر **نقل العمل المتأثر**. تنتقل العمليات التي فقدت موعدها إلى أقرب وقت متاح وتتبعها الخطوات اللاحقة. تبقى الساعات المنفذة. اختر **استؤنف العمل** عندما تجهز الآلة.

## Rework units

1. The inspector records rework for a lot. The lot goes on hold. Choose **Rework units** and select that decision. Enter the defect, **Approved repair method**, repair operations with minutes and any repair material.
2. Every rework belongs to a non-conformance report. Select an open report for this lot, or give the severity and **Correct by** date to raise one. A second rework of the same lot continues the same report.
3. A different manager chooses **Approve rework**. This opens one rework order for the whole lot. The order cannot be completed until an inspector confirms the repair materials. It returns the same lot in the same quantity.
4. The lot stays on hold after the repair. An inspector decides it again and records the correction. If the batch has acceptance criteria, each value must be recorded again after the repair. The report is closed separately, after the lot has a final decision.
5. Finance sees **Rework cost**. By default it is a loss and does not raise the value of the units. Finance decides under **Repair and reversal losses** whether the project or the company bears it. A company setting can keep it in the value of the units instead.

## إعادة العمل على الوحدات

1. يسجل الفاحص قرار إعادة العمل على الدفعة فتُحجز. اختر **إعادة العمل على الوحدات** وحدد هذا القرار. أدخل العيب و**طريقة الإصلاح المعتمدة** وعمليات الإصلاح بالدقائق وأي مواد إصلاح.
2. ترتبط كل إعادة عمل بتقرير عدم مطابقة. حدد تقريرًا مفتوحًا لهذه الدفعة، أو أدخل درجة الخطورة و**موعد التصحيح** لإنشاء تقرير. تستمر إعادة العمل الثانية للدفعة نفسها تحت التقرير نفسه.
3. يختار مدير آخر **اعتماد إعادة العمل** فيُفتح أمر واحد للدفعة كاملة. لا يكتمل الأمر حتى يعتمد الفاحص فحص مواد الإصلاح. ويعيد الدفعة نفسها بالكمية نفسها.
4. تبقى الدفعة محجوزة بعد الإصلاح حتى يقرر الفاحص بشأنها من جديد ويسجل التصحيح. إذا كانت للدفعة معايير قبول فيجب تسجيل كل قيمة من جديد بعد الإصلاح. يُغلق التقرير بخطوة مستقلة بعد صدور القرار النهائي للدفعة.
5. ترى المالية **تكلفة إعادة العمل**. تُعد خسارة افتراضيًا ولا ترفع قيمة الوحدات. تقرر المالية من شاشة **خسائر الإصلاح والعكس** هل يتحملها المشروع أم الشركة. ويمكن لإعداد في الشركة أن يبقيها ضمن قيمة الوحدات بدلاً من ذلك.

## Set limits and record measured values

1. Before submitting engineering, open **Acceptance criteria**. Enter what is measured, the unit, the limit and the drawing or specification clause. The system suggests no limit. The responsible engineer supplies each one. Leave the page empty if none apply.
2. During inspection choose **Record measured values**. Select the lot and the criterion, then enter the value and its test record. **Within limits** shows the result. A value cannot be edited. Record a new one after a retest.
3. A lot can pass only when the latest value of every criterion is within its limits. Units kept from an earlier revision are measured against that revision's limits.

## تحديد الحدود وتسجيل القيم المقاسة

1. قبل إرسال المراجعة الهندسية افتح **معايير القبول**. أدخل ما يتم قياسه ووحدته وحدّه وبند المخطط أو المواصفة. لا يقترح النظام أي حد. يحدد المهندس المسؤول كل حد. اترك الصفحة فارغة إذا لم ينطبق أي معيار.
2. أثناء الفحص اختر **تسجيل القيم المقاسة**. حدد الدفعة والمعيار ثم أدخل القيمة وسجل الاختبار. يعرض **ضمن الحدود** النتيجة. لا يمكن تعديل القيمة. سجّل قيمة جديدة بعد إعادة الاختبار.
3. لا تجتاز الدفعة الفحص إلا إذا كانت أحدث قيمة لكل معيار ضمن حدوده. تُقاس الوحدات المحتفظ بها من إصدار سابق وفق حدود ذلك الإصدار.

## Split or join lots

1. Do this before the lot is judged, for example when one unit of ten is chipped. As an independent inspector, open the batch and choose **Split or join lots**. Enter the reason and the **Label record**.
2. Name each new lot and give its quantity. Units you do not list keep their number. To number each unit, choose **Number every unit**. Then choose **Give new numbers**.
3. Measure and judge every new lot on its own. The trace report shows the old and the new number. No cost and no quantity changes. A lot that already has a decision keeps its number.

## تقسيم الدفعات أو دمجها

1. نفّذ ذلك قبل البت في الدفعة، مثلاً عند تلف وحدة واحدة من عشر. بصفتك فاحصًا مستقلاً افتح دفعة التصنيع واختر **تقسيم الدفعات أو دمجها**. أدخل السبب و**سجل الملصقات**.
2. أعطِ كل دفعة جديدة رقمًا وكمية. تحتفظ الوحدات غير المدرجة برقمها. لترقيم كل وحدة اختر **ترقيم كل وحدة**. ثم اختر **إعطاء أرقام جديدة**.
3. قِس كل دفعة جديدة وبتّ فيها على حدة. يعرض تقرير التتبع الرقم القديم والجديد. لا تتغير أي تكلفة أو كمية. تحتفظ الدفعة التي صدر قرار بشأنها برقمها.

## Reverse completed production

1. Use this when an order was completed by mistake or its units were taken apart, and every component can be used again. All its units and offcuts must still be in the workshop, without a final decision. Choose **Reverse production** under **Production and cost** and record what happened.
2. A different person in Finance chooses who bears the lost labour and overhead, then **Approve and reverse**. The components return to stock at the cost they were used at. The units leave stock. A new order opens for the same quantity.
3. Inspect the components again and use a new lot number. The original order, its lot and its records stay in the history. Units that cannot be taken apart are rejected and scrapped instead.

## عكس الإنتاج المكتمل

1. استخدم ذلك عندما يُكمل أمر بالخطأ أو تُفكك وحداته ويمكن استخدام كل مكوناته مرة أخرى. يجب أن تبقى كل وحداته وبقايا القص في الورشة دون قرار نهائي. اختر **عكس الإنتاج** ضمن **الإنتاج والتكلفة** وسجّل ما حدث.
2. يحدد شخص آخر من المالية من يتحمل العمالة والنفقات العامة المفقودة، ثم يختار **اعتماد وعكس**. تعود المكونات إلى المخزون بالتكلفة التي استُخدمت بها. تخرج الوحدات من المخزون. ويُفتح أمر جديد بالكمية نفسها.
3. افحص المكونات من جديد واستخدم رقم دفعة جديدًا. يبقى الأمر الأصلي ودفعته وسجلاته في التاريخ. أما الوحدات التي لا يمكن تفكيكها فتُرفض وتُتلف.

## Share stock between projects

1. A second project needs the same unit sooner, or lacks components that another batch bought. Open the batch that needs them and choose **Use stock of another batch**. Choose the units or components and record why.
2. A different manager chooses **Approve sharing**. No stock moves and nothing is posted. For units, an independent inspector then records the receiving inspection for this project and chooses **Confirm receiving inspection**.
3. The project that installs the units pays for them at site issue. The other batch still owes its own project the same number, so it needs an approved replacement. For components it can choose **Buy again**. Before release, unused units can go back with **Give back**.

## مشاركة المخزون بين المشاريع

1. قد يحتاج مشروع ثانٍ إلى الوحدة نفسها أبكر، أو تنقصه مكونات اشترتها دفعة تصنيع أخرى. افتح دفعة التصنيع المحتاجة واختر **استخدام مخزون دفعة أخرى**. حدد الوحدات أو المكونات وسجّل السبب.
2. يختار مدير آخر **اعتماد المشاركة**. لا يتحرك مخزون ولا يُرحّل شيء. وللوحدات يسجل فاحص مستقل فحص الاستلام لهذا المشروع ثم يختار **تأكيد فحص الاستلام**.
3. يدفع تكلفة الوحدات المشروع الذي يركّبها عند الصرف إلى الموقع. وتبقى دفعة التصنيع الأخرى مدينة لمشروعها بالعدد نفسه، فتحتاج إلى استبدال معتمد. وللمكونات يمكنها اختيار **إعادة الشراء**. ويمكن قبل الإفراج إعادة الوحدات غير المستخدمة باختيار **إعادة**.

## Handle a supplier recall

1. Open **Supplier recalls**. Enter the supplier, the number of the notice, the reason and the lots that were delivered. Choose **Place on hold**. Every unit made from those lots is found and held, in every project.
2. For each lot, a different inspector records the test and chooses **Safe to use** or **Take out of use**. Return recalled supplies to the supplier through their receipt, scrap them, or record their removal from site.
3. Choose **Look for more lots** before closing. A manager who did not place the recall records the conclusion and chooses **Close recall**. A lot that was never declared safe stays on hold. The recall creates no supplier credit. Finance can link posted credit notes.

## التعامل مع استدعاء المورد

1. افتح **استدعاءات الموردين**. أدخل المورد ورقم الإشعار والسبب والدفعات التي سُلّمت. اختر **حجز**. فيُعثر على كل وحدة صُنعت من تلك الدفعات وتُحجز في جميع المشاريع.
2. لكل دفعة يسجل فاحص آخر الاختبار ويختار **آمنة للاستخدام** أو **السحب من الاستخدام**. أعد المواد المستدعاة إلى المورد من خلال سند استلامها، أو أتلفها، أو سجّل إزالتها من الموقع.
3. اختر **البحث عن دفعات أخرى** قبل الإغلاق. يسجل الخلاصة مدير لم يضع الاستدعاء ثم يختار **إغلاق الاستدعاء**. تبقى محجوزة كل دفعة لم تُعلن سلامتها. لا ينشئ الاستدعاء رصيدًا دائنًا لدى المورد. ويمكن للمالية ربط الإشعارات الدائنة المرحّلة.

## Send goods to a subcontractor

1. Open the batch and choose **Send to a subcontractor**. Choose the subcontractor, the work, the lot and the quantity. Enter the delivery note and the due date, then choose **Send out**. The goods stay in the company's stock at the same value.
2. For every return enter the quantity and the new delivery note, then choose **Receive back**. Report missing or damaged goods with **Record loss or damage**. That opens a scrap record for a second person.
3. The batch cannot be released or accepted while its goods are away. Order and pay for the work through purchasing, and link that order to the record.

## إرسال مواد إلى مقاول باطن

1. افتح دفعة التصنيع واختر **إرسال إلى مقاول باطن**. حدد مقاول الباطن والعمل والدفعة والكمية. أدخل سند التسليم وتاريخ الإعادة، ثم اختر **إرسال**. تبقى المواد ضمن مخزون الشركة بالقيمة نفسها.
2. عند كل إعادة أدخل الكمية وسند التسليم الجديد ثم اختر **استلام العائد**. أبلغ عن المفقود أو التالف باختيار **تسجيل فقد أو تلف**. فيُفتح سجل إتلاف ليقرره شخص ثانٍ.
3. لا يمكن الإفراج عن دفعة التصنيع أو قبولها وموادها في الخارج. اطلب العمل وادفع مقابله من خلال المشتريات، واربط ذلك الأمر بالسجل.

## Check and correct cost

1. Finance opens **Fabrication cost check**. Each row compares stock, journals, project control and the project account for one batch. Filter the rows that need a correction or a decision.
2. When a supplier bill arrives late or at another price, choose **Correct posted cost** on the batch. The system calculates every amount. One finance user prepares it and another chooses **Post correction**. The company limit sets how much one person may post. It starts at zero.
3. Under **Repair and reversal losses** choose the project or the company, then **Post loss**. A different person must decide. Closed projects, locked periods and dates before the last stock closing are refused.

## فحص التكلفة وتصحيحها

1. تفتح المالية **فحص تكلفة التصنيع**. يقارن كل صف المخزون والقيود وضبط المشروع وحساب المشروع لدفعة تصنيع واحدة. صفِّ الصفوف التي تحتاج إلى تصحيح أو قرار.
2. عندما تصل فاتورة المورد متأخرة أو بسعر مختلف اختر **تصحيح التكلفة المرحّلة** في دفعة التصنيع. يحسب النظام كل المبالغ. يعد التصحيح مستخدم من المالية ويختار آخر **ترحيل التصحيح**. يحدد سقف الشركة ما يجوز لشخص واحد ترحيله، ويبدأ من صفر.
3. من **خسائر الإصلاح والعكس** حدد المشروع أو الشركة ثم اختر **ترحيل الخسارة**. يجب أن يقرر شخص آخر. تُرفض المشاريع المغلقة والفترات المقفلة والتواريخ السابقة لآخر إقفال للمخزون.

## Your dashboard and help

1. Your dashboard lists the fabrication work that waits for your role, such as lots to inspect, scrap to decide or goods overdue from subcontractors. Each row opens the same records it counts. Rows with nothing to do are hidden.
2. The Production Manager sees batches, units passed and rejected, first-time pass rate and promised dates. The Production Operator sees operations that are ready or running.
3. The documentation page has five fabrication articles in English and Arabic. The report page lists fabrication releases, the cost check, scrap by cause, workshop capacity and goods at subcontractors.

## لوحة المعلومات والمساعدة

1. تعرض لوحة معلوماتك أعمال التصنيع التي تنتظر دورك، مثل دفعات للفحص أو إتلاف للقرار أو مواد متأخرة لدى مقاولي الباطن. يفتح كل صف السجلات نفسها التي يحصيها. وتُخفى الصفوف التي لا تتطلب عملاً.
2. يرى مدير الإنتاج دفعات التصنيع والوحدات المقبولة والمرفوضة ونسبة القبول من المرة الأولى والتواريخ الموعودة. ويرى مشغّل الإنتاج العمليات الجاهزة أو الجارية.
3. تتضمن صفحة التوثيق خمس مقالات عن التصنيع بالعربية والإنجليزية. وتعرض صفحة التقارير أذونات التصنيع وفحص التكلفة والإتلاف حسب السبب وطاقة الورشة والمواد لدى مقاولي الباطن.
