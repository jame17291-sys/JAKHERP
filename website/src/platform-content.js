// Implemented workflows illustrated with fictional demonstration records.
export const platformLabels = {
  "en": {
    "sequence": "CONNECTED WORKFLOW",
    "team": "What your team does",
    "output": "What the system produces",
    "next": "What it connects to",
    "explore": "Explore this workflow",
    "tour": "Take the product tour"
  },
  "ar": {
    "sequence": "مسار عمل مترابط",
    "team": "ما يفعله فريقك",
    "output": "ما ينتجه النظام",
    "next": "ما يرتبط به",
    "explore": "استكشف مسار العمل",
    "tour": "ابدأ جولة المنتج"
  }
};

export const platformModules = [
  {
    "workflowId": "tendering-estimating",
    "file": "estimate",
    "en": {
      "eyebrow": "TENDERING & BOQ ESTIMATING",
      "title": "Keep the reasoning behind every BOQ rate.",
      "intro": "Keep quantities, resource costs and allowances together so the commercial team can explain each BOQ rate before handover.",
      "team": "Review Excel sources, units and quantities. Price materials, labour, plant and specialist work, with indirect allowances, overhead and markup shown separately. Compare added, removed and revised items in either language before approval.",
      "output": "The locked estimate keeps the reviewed pricing basis and source references. Handover creates draft budgets for separate approval.",
      "next": [
        "Approved estimate version",
        "Linked draft quotation",
        "Project and draft WBS budgets"
      ],
      "alt": "JAKH BOQ estimate showing item quantities and reviewed cost and selling values, using fictional demonstration data",
      "caption": "Actual JAKH estimate with fictional records. The approved estimate is the basis for handover."
    },
    "ar": {
      "eyebrow": "المناقصات وتقدير جدول الكميات",
      "title": "احتفظ بأساس كل سعر في جدول الكميات.",
      "intro": "اجمع الكميات وتكاليف الموارد والمخصصات ليشرح الفريق التجاري سعر كل بند قبل تسليم الدراسة للتنفيذ.",
      "team": "راجع مصدر Excel والوحدات والكميات. سعّر المواد والعمالة والمعدات والأعمال المتخصصة، وافصل المخصصات غير المباشرة والمصاريف العامة ونسبة الإضافة. قارن البنود المضافة والمحذوفة والمعدّلة بأي من اللغتين قبل الاعتماد.",
      "output": "تحفظ الدراسة المقفلة أساس التسعير ومراجع المصدر. ينشئ التسليم مسودات ميزانيات تحتاج إلى اعتماد مستقل.",
      "next": [
        "إصدار الدراسة المعتمد",
        "مسودة عرض السعر المرتبطة",
        "المشروع ومسودات ميزانيات هيكل تجزئة العمل"
      ],
      "alt": "دراسة جدول كميات في JAKH تعرض كميات البنود وقيم التكلفة والبيع المراجعة ببيانات تجريبية خيالية",
      "caption": "شاشة دراسة فعلية من JAKH بسجلات خيالية. الدراسة المعتمدة هي أساس التسليم."
    }
  },
  {
    "workflowId": "projects-contracts",
    "file": "sales-order",
    "en": {
      "eyebrow": "PROJECTS & BUDGET HANDOVER",
      "title": "Give the project team a usable execution budget.",
      "intro": "Give the project manager the awarded scope and reviewed cost allowances. Keep the selling value and execution budget distinct.",
      "team": "Follow the sales order to its estimate, contract and project. Review the work breakdown structure (WBS), cost codes and building allocations before releasing the execution budget.",
      "output": "Linked draft records retain the approved estimate’s cost basis. Keep the original budget visible alongside separately approved revisions.",
      "next": [
        "Project and contract",
        "WBS and released cost budget",
        "Requisitions and approved budget revisions"
      ],
      "alt": "JAKH sales order with smart buttons for its estimate, contract, client invoices and awarded project, using fictional records",
      "caption": "Actual JAKH sales order with fictional records. Smart buttons open related records within the user’s access."
    },
    "ar": {
      "eyebrow": "المشاريع وتسليم الميزانية",
      "title": "حوّل نطاق الترسية إلى أساس واضح للتنفيذ.",
      "intro": "سلّم مدير المشروع نطاق الترسية ومخصصات التكلفة المراجعة، مع فصل قيمة البيع عن ميزانية التنفيذ.",
      "team": "تتبع أمر البيع إلى الدراسة والعقد والمشروع. راجع هيكل تجزئة العمل ورموز التكلفة وتوزيعات المباني قبل إطلاق الميزانية.",
      "output": "تحتفظ المسودات المترابطة بأساس تكلفة الدراسة المعتمدة. راجع الميزانية الأصلية إلى جانب التعديلات المعتمدة عند تغير النطاق.",
      "next": [
        "المشروع والعقد",
        "هيكل تجزئة العمل وميزانية التكلفة بعد إطلاقها",
        "طلبات الشراء ومراجعات الميزانية المعتمدة"
      ],
      "alt": "أمر بيع في JAKH بأزرار ذكية للدراسة والعقد وفواتير العميل والمشروع المُرسى، بسجلات خيالية",
      "caption": "أمر بيع فعلي من JAKH بسجلات خيالية. تفتح الأزرار الذكية السجلات المرتبطة ضمن صلاحيات المستخدم."
    }
  },
  {
    "workflowId": "procurement-site-operations",
    "file": "materials",
    "en": {
      "eyebrow": "PROCUREMENT & SITE MATERIALS",
      "title": "See what was ordered, received, issued and returned.",
      "intro": "Follow material quantities from approved demand to site use, so the team can explain deliveries, consumption and remaining stock.",
      "team": "Raise requisitions against the WBS and cost code. Review the budget, follow purchase orders, and record partial receipts, site issues and unused-material returns. Match supplier bills to linked receipts and credits.",
      "output": "Each movement retains its source and project allocation. Stock, consumption, supplier billing and payment remain separate records.",
      "next": [
        "Purchase order and warehouse receipts",
        "Project issues and material returns",
        "Supplier bills, credits and payment records"
      ],
      "alt": "JAKH material issue record connected to project and source documents, using fictional demonstration records",
      "caption": "Actual JAKH material screen with fictional records. Receipt and site consumption are different events."
    },
    "ar": {
      "eyebrow": "المشتريات ومواد الموقع",
      "title": "اعرف ما طُلب وما استُلم وما صُرف وما أُعيد.",
      "intro": "تتبع كميات المواد من الطلب المعتمد إلى استخدامها في الموقع، لتفسير التوريدات والاستهلاك والمخزون المتبقي.",
      "team": "أنشئ الطلبات وفق هيكل تجزئة العمل ورمز التكلفة. راجع الميزانية وتابع أوامر الشراء، وسجل الاستلامات الجزئية والصرف للموقع وإرجاع المواد غير المستخدمة. طابق فواتير المورد مع الاستلامات والإشعارات الدائنة المرتبطة.",
      "output": "تحتفظ كل حركة بمصدرها وتخصيصها للمشروع. وتبقى سجلات المخزون والاستهلاك وفواتير المورد والسداد منفصلة.",
      "next": [
        "أمر الشراء واستلامات المخزن",
        "الصرف للمشروع وإرجاع المواد",
        "فواتير المورد والإشعارات الدائنة وسجلات السداد"
      ],
      "alt": "سجل صرف مواد في JAKH مرتبط بالمشروع ومستندات المصدر، بسجلات تجريبية خيالية",
      "caption": "شاشة مواد فعلية من JAKH بسجلات خيالية. الاستلام واستهلاك الموقع حدثان مختلفان."
    }
  },
  {
    "workflowId": "commercial-certificates-variations",
    "file": "certificate",
    "en": {
      "eyebrow": "CERTIFICATES, VARIATIONS & SUBCONTRACTS",
      "title": "Follow measured work through billing and settlement.",
      "intro": "Review variation orders, client progress billing and subcontract payments. Trace each amount from measured work to its invoice and payment record.",
      "team": "Review cumulative measurements, eligible approved variations, retention and advance recovery in interim certificates. Connect accepted subcontract service entries to valuations and certificates before reviewing supplier bills.",
      "output": "Certificates show gross work, deductions and the current amount. Approved certificates can prepare draft invoices or bills; posting and payment are separate steps.",
      "next": [
        "Client invoice or subcontractor bill",
        "Payment and reconciliation records",
        "Retention release and final-account review"
      ],
      "alt": "JAKH client certificate showing cumulative measured work, retention and advance recovery, using fictional records",
      "caption": "Actual JAKH certificate with fictional records. Customer and subcontract retention have separate release reviews."
    },
    "ar": {
      "eyebrow": "المستخلصات وأوامر التغيير ومقاولو الباطن",
      "title": "تتبع الأعمال المقاسة حتى الفوترة والتسوية.",
      "intro": "راجع أوامر التغيير وفوترة دفعات العميل ومدفوعات الباطن. تتبع كل مبلغ من الأعمال المقاسة إلى الفاتورة وسجل السداد.",
      "team": "راجع القياسات التراكمية وأوامر التغيير المعتمدة المؤهلة والمحتجزات واسترداد الدفعات المقدمة في المستخلصات المرحلية. اربط محاضر قبول أعمال مقاولي الباطن بالتقييمات والمستخلصات قبل مراجعة فواتير المورد.",
      "output": "توضح المستخلصات إجمالي الأعمال والاستقطاعات ومبلغ الفترة. يمكن أن تُجهّز المستخلصات المعتمدة مسودات فواتير العميل أو مقاول الباطن؛ ويظل الترحيل والسداد خطوتين مستقلتين.",
      "next": [
        "فاتورة العميل أو فاتورة مقاول الباطن",
        "سجلات السداد والتسوية",
        "الإفراج عن الاحتجاز ومراجعة الحساب الختامي"
      ],
      "alt": "مستخلص عميل في JAKH يعرض الأعمال المقاسة تراكمياً والمحتجزات واسترداد الدفعة المقدمة، بسجلات خيالية",
      "caption": "مستخلص فعلي من JAKH بسجلات خيالية. الإفراج عن محتجزات العميل والباطن يخضع لمراجعات منفصلة."
    }
  },
  {
    "workflowId": "cost-control-finance-reporting",
    "file": "project-control",
    "en": {
      "eyebrow": "COST CONTROL & REPORTING",
      "title": "See the expected final cost behind today’s figures.",
      "intro": "Review budget, commitments, posted actuals and the completion forecast together. Low invoiced cost can hide work still to deliver.",
      "team": "Trace commitments and costs to their source records. Review cost-to-complete, keeping outstanding commitments separate from uncommitted remaining work to avoid counting the same scope twice.",
      "output": "Reports keep physical, certified and billed progress apart, within your permissions. Export them to CSV or print them for reconciliation.",
      "next": [
        "Contributing cost and commitment records",
        "Controlled forecast and budget revisions",
        "Project reports and financial reconciliation"
      ],
      "alt": "JAKH detailed project dashboard with budget, commitment, posted actual cost and forecast measures, using fictional records",
      "caption": "Actual JAKH dashboard with fictional records. Review the assumptions behind each forecast."
    },
    "ar": {
      "eyebrow": "رقابة التكلفة والتقارير",
      "title": "فسّر التكلفة المتوقعة عند الإتمام، لا تكلفة اليوم فقط.",
      "intro": "راجع الميزانية والالتزامات والتكاليف المرحلة وتوقع الإتمام معًا، واحتسب تكلفة الأعمال المتبقية عند تقييم موقف المشروع.",
      "team": "تتبع الالتزامات والتكاليف إلى سجلات المصدر. راجع تكلفة الأعمال المتبقية حتى الإتمام، وافصل الالتزامات القائمة عن الأعمال غير المتعاقد عليها لتجنب احتساب النطاق نفسه مرتين.",
      "output": "تفصل التقارير بين الإنجاز الفعلي والمعتمد والمفوتر ضمن صلاحياتك. صدّرها إلى CSV أو اطبعها للمطابقة.",
      "next": [
        "سجلات التكلفة والالتزامات المساهمة",
        "التوقعات ومراجعات الميزانية الخاضعة للضبط",
        "تقارير المشروع والتسوية المالية"
      ],
      "alt": "لوحة مشروع تفصيلية في JAKH تعرض الميزانية والالتزامات والتكلفة الفعلية المرحلة والتوقعات، بسجلات خيالية",
      "caption": "لوحة JAKH فعلية بسجلات خيالية. راجع الافتراضات وراء كل توقع."
    }
  }
];
