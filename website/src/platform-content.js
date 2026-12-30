// Implemented workflows illustrated with fictional demonstration records.
export const platformLabels = {
  "en": {
    "sequence": "CONNECTED WORKFLOW",
    "team": "What your team does",
    "output": "What you get",
    "next": "Where it goes next",
    "explore": "See this workflow",
    "tour": "Take the product tour"
  },
  "ar": {
    "sequence": "مسار عمل مترابط",
    "team": "ما يفعله فريقك",
    "output": "ما تحصل عليه",
    "next": "إلى أين ينتقل بعد ذلك",
    "explore": "اطّلع على مسار العمل",
    "tour": "ابدأ جولة المنتج"
  }
};

export const platformModules = [
  {
    "workflowId": "tendering-estimating",
    "file": "estimate",
    "en": {
      "eyebrow": "TENDERING & BOQ ESTIMATING",
      "title": "Know what every BOQ rate is made of.",
      "intro": "Keep the quantities, the resource costs and the markup together, so anyone can explain a price after the job is won.",
      "team": "Import the Excel BOQ, price materials, labour, plant and specialist work, and keep overheads and markup apart. Compare two versions before you approve.",
      "output": "A locked estimate that still shows how it was priced. It creates draft budgets, which your team approves separately.",
      "next": [
        "Approved estimate",
        "Draft quotation",
        "Project and draft budgets"
      ],
      "alt": "JAKH BOQ estimate showing item quantities and reviewed cost and selling values, using fictional demonstration data",
      "caption": "Actual JAKH estimate with fictional records."
    },
    "ar": {
      "eyebrow": "المناقصات وتقدير جدول الكميات",
      "title": "اعرف ممّ يتكوّن كل سعر في جدول الكميات.",
      "intro": "احفظ الكميات وتكاليف الموارد ونسبة الإضافة معاً، ليتمكن أي شخص من شرح السعر بعد الفوز بالمشروع.",
      "team": "استورد جدول الكميات من Excel، وسعّر المواد والعمالة والآليات والأعمال المتخصصة، وافصل المصاريف العامة ونسبة الإضافة. قارن نسختين قبل الاعتماد.",
      "output": "دراسة مقفلة تُظهر كيف سُعّرت. تنشئ مسودات ميزانيات يعتمدها فريقك في خطوة منفصلة.",
      "next": [
        "الدراسة المعتمدة",
        "مسودة عرض السعر",
        "المشروع ومسودات الميزانية"
      ],
      "alt": "دراسة جدول كميات في JAKH تعرض كميات البنود وقيم التكلفة والبيع المراجعة ببيانات تجريبية خيالية",
      "caption": "شاشة دراسة فعلية من JAKH بسجلات خيالية."
    }
  },
  {
    "workflowId": "projects-contracts",
    "file": "sales-order",
    "en": {
      "eyebrow": "PROJECTS & BUDGET HANDOVER",
      "title": "Give the project team a budget they can spend.",
      "intro": "The project manager gets the scope you won and the costs behind it. What the client pays stays apart from what you plan to spend.",
      "team": "Go from the sales order to its estimate, contract and project. Check the work packages (WBS), cost codes and buildings, then release the budget.",
      "output": "A project budget built from the approved estimate. The first budget stays visible beside every approved change.",
      "next": [
        "Project and contract",
        "Released cost budget",
        "Purchase requests and budget changes"
      ],
      "alt": "JAKH sales order with smart buttons for its estimate, contract, client invoices and awarded project, using fictional records",
      "caption": "Actual JAKH sales order with fictional records."
    },
    "ar": {
      "eyebrow": "المشاريع وتسليم الميزانية",
      "title": "امنح فريق المشروع ميزانية يصرف منها.",
      "intro": "يحصل مدير المشروع على النطاق الذي فزت به والتكاليف وراءه، ويبقى ما يدفعه العميل منفصلاً عمّا تخطط لصرفه.",
      "team": "انتقل من أمر البيع إلى الدراسة والعقد والمشروع. راجع حزم العمل (WBS) ورموز التكلفة والمباني، ثم أطلق الميزانية.",
      "output": "ميزانية مشروع مبنية على الدراسة المعتمدة، وتبقى الميزانية الأولى ظاهرة بجانب كل تعديل معتمد.",
      "next": [
        "المشروع والعقد",
        "ميزانية التكلفة بعد إطلاقها",
        "طلبات الشراء وتعديلات الميزانية"
      ],
      "alt": "أمر بيع في JAKH بأزرار ذكية للدراسة والعقد وفواتير العميل والمشروع المُرسى، بسجلات خيالية",
      "caption": "أمر بيع فعلي من JAKH بسجلات خيالية."
    }
  },
  {
    "workflowId": "procurement-site-operations",
    "file": "materials",
    "en": {
      "eyebrow": "PROCUREMENT & SITE MATERIALS",
      "title": "See what was ordered, received, used and returned.",
      "intro": "Follow every quantity from the request to the site, so you can explain what arrived, what was used and what is left.",
      "team": "Request materials for a work package, check the budget and place the order. Record part deliveries, site issues and returns, then match the supplier’s bill to what arrived.",
      "output": "Each movement shows where it came from and which project it went to. Stock, use, billing and payment stay separate.",
      "next": [
        "Purchase orders and receipts",
        "Site issues and returns",
        "Supplier bills, credits and payments"
      ],
      "alt": "JAKH material issue record connected to project and source documents, using fictional demonstration records",
      "caption": "Actual JAKH material screen with fictional records."
    },
    "ar": {
      "eyebrow": "المشتريات ومواد الموقع",
      "title": "اعرف ما طُلب وما وصل وما استُخدم وما أُعيد.",
      "intro": "تابع كل كمية من الطلب حتى الموقع، لتتمكن من شرح ما وصل وما استُخدم وما تبقى.",
      "team": "اطلب المواد لحزمة العمل وراجع الميزانية وأصدر أمر الشراء. سجّل التوريدات الجزئية والصرف للموقع والمرتجعات، ثم طابق فاتورة المورد مع ما وصل.",
      "output": "تُظهر كل حركة مصدرها والمشروع الذي ذهبت إليه. ويبقى المخزون والاستهلاك والفوترة والدفع منفصلة.",
      "next": [
        "أوامر الشراء والاستلامات",
        "الصرف للموقع والمرتجعات",
        "فواتير الموردين والإشعارات الدائنة والدفعات"
      ],
      "alt": "سجل صرف مواد في JAKH مرتبط بالمشروع ومستندات المصدر، بسجلات تجريبية خيالية",
      "caption": "شاشة مواد فعلية من JAKH بسجلات خيالية."
    }
  },
  {
    "workflowId": "commercial-certificates-variations",
    "file": "certificate",
    "en": {
      "eyebrow": "CERTIFICATES, VARIATIONS & SUBCONTRACTS",
      "title": "Follow the work until the money arrives.",
      "intro": "See every variation, certificate and subcontract payment, from the measured work to the invoice and the payment.",
      "team": "Measure the work, add approved variations, and take off retention and advance recovery. Do the same for subcontractors, from the work you accepted.",
      "output": "Certificates that show the gross work, each deduction and the amount due. An approved certificate can prepare a draft invoice or bill; posting and payment are separate steps.",
      "next": [
        "Client invoice or subcontractor bill",
        "Payments",
        "Retention release and final account"
      ],
      "alt": "JAKH client certificate showing cumulative measured work, retention and advance recovery, using fictional records",
      "caption": "Actual JAKH certificate with fictional records."
    },
    "ar": {
      "eyebrow": "المستخلصات وأوامر التغيير ومقاولو الباطن",
      "title": "تابع العمل حتى تصل الدفعة.",
      "intro": "اطّلع على كل أمر تغيير ومستخلص ودفعة لمقاول باطن، من الأعمال المقاسة إلى الفاتورة والسداد.",
      "team": "قِس الأعمال وأضف أوامر التغيير المعتمدة، واخصم المحتجزات واسترداد الدفعة المقدمة. وافعل الشيء نفسه لمقاولي الباطن بناءً على الأعمال التي قبلتها.",
      "output": "مستخلصات توضح إجمالي الأعمال وكل استقطاع والمبلغ المستحق. يمكن للمستخلص المعتمد تجهيز مسودة فاتورة، ويبقى الترحيل والدفع خطوتين منفصلتين.",
      "next": [
        "فاتورة العميل أو فاتورة مقاول الباطن",
        "الدفعات",
        "الإفراج عن المحتجزات والحساب الختامي"
      ],
      "alt": "مستخلص عميل في JAKH يعرض الأعمال المقاسة تراكمياً والمحتجزات واسترداد الدفعة المقدمة، بسجلات خيالية",
      "caption": "مستخلص فعلي من JAKH بسجلات خيالية."
    }
  },
  {
    "workflowId": "cost-control-finance-reporting",
    "file": "project-control",
    "en": {
      "eyebrow": "COST CONTROL & REPORTING",
      "title": "See where the job will finish.",
      "intro": "Put the budget, the orders, the spending and the forecast side by side. A low cost today can hide work you have not paid for yet.",
      "team": "Open the orders and bills behind each figure. Estimate what is left to do, and keep it apart from what is already ordered so nothing is counted twice.",
      "output": "Reports that keep work done, work certified and work billed apart. Export them to CSV or print them.",
      "next": [
        "Orders and bills behind the cost",
        "Forecast and budget changes",
        "Project and finance reports"
      ],
      "alt": "JAKH detailed project dashboard with budget, commitment, posted actual cost and forecast measures, using fictional records",
      "caption": "Actual JAKH dashboard with fictional records."
    },
    "ar": {
      "eyebrow": "رقابة التكلفة والتقارير",
      "title": "اعرف أين ستنتهي تكلفة المشروع.",
      "intro": "ضع الميزانية وأوامر الشراء والمصروف والتوقعات جنباً إلى جنب. فانخفاض التكلفة اليوم قد يخفي أعمالاً لم تدفع ثمنها بعد.",
      "team": "افتح أوامر الشراء والفواتير وراء كل رقم. قدّر ما بقي تنفيذه، وافصله عمّا طُلب بالفعل حتى لا يُحتسب شيء مرتين.",
      "output": "تقارير تفصل ما نُفّذ وما اعتُمد وما فُوتر. صدّرها إلى CSV أو اطبعها.",
      "next": [
        "أوامر الشراء والفواتير وراء التكلفة",
        "تعديلات التوقعات والميزانية",
        "تقارير المشروع والمالية"
      ],
      "alt": "لوحة مشروع تفصيلية في JAKH تعرض الميزانية والالتزامات والتكلفة الفعلية المرحلة والتوقعات، بسجلات خيالية",
      "caption": "لوحة JAKH فعلية بسجلات خيالية."
    }
  }
];
