"""Opt-in guided demo. No ERP context, history, arbitrary text or tools cross this boundary."""
import http.client
import json
import time
from pathlib import Path


MODEL = 'gemini-3.1-flash-lite'
HOST = 'generativelanguage.googleapis.com'
PATH = '/v1beta/models/' + MODEL + ':generateContent'
VERSION = 'guided-gemini-v1'
LIMIT = 5
QUESTIONS = {
    'en': (
        'A sample project has AED 500,000 revenue and AED 425,000 cost. What is the margin?',
        'A fictional invoice for AED 80,000 has 5% retention. How much is payable before tax?',
        'A sample site has 90 bags of cement and uses 15 daily. When should we reorder with a two-day lead time?',
        'What should I check before submitting a sample payment application?',
        'A fictional performance guarantee expires in 14 days. What should the contracts team check?',
    ),
    'ar': (
        'إيرادات مشروع افتراضي 500,000 درهم وتكلفته 425,000 درهم. ما هامش الربح؟',
        'فاتورة افتراضية بقيمة 80,000 درهم ونسبة الاحتجاز 5%. ما المبلغ المستحق قبل الضريبة؟',
        'في موقع افتراضي 90 كيس أسمنت ونستهلك 15 كيساً يومياً. متى نطلب المزيد إذا استغرق التوريد يومين؟',
        'ما الذي أراجعه قبل تقديم مستخلص أعمال تجريبي؟',
        'ينتهي ضمان حسن التنفيذ لمشروع افتراضي بعد 14 يوماً. ماذا يراجع فريق العقود؟',
    ),
}
NOTICE = {
    'en': 'Guided demo for adults. Choose up to five examples daily. Google Gemini may review and train on '
          'these fictional questions and answers. No ERP data is sent. Answers can be wrong. JAKH keeps '
          'the exchange for up to 12 months. Confirm you are 18+ and in the UAE.',
    'ar': 'عرض تجريبي للبالغين. اختر حتى خمسة أمثلة يومياً. قد تراجع Google Gemini الأسئلة والأجوبة '
          'الافتراضية وتستخدمها للتدريب. لا نرسل بيانات النظام. قد تخطئ الإجابات. تحتفظ جاخ بالمحادثة '
          'لمدة تصل إلى 12 شهراً. أكّد أن عمرك 18 عاماً أو أكثر وأنك في الإمارات.',
}


CREDENTIAL = Path('/run/control/guided-demo')


def key(db):
    """Only the demo release mounts this file. The first line binds it to one database."""
    try:
        target, secret = CREDENTIAL.read_text(encoding='ascii').splitlines()
        if target == db and db and secret.strip():
            return secret.strip()
    except (OSError, ValueError):
        pass
    return None


def generate(secret, language, question):
    choices = QUESTIONS.get(language, ())
    if not secret or question not in choices:
        return '', 'invalid_sample'
    prompt = ('Answer this fictional construction example in %s in under 100 words. Show calculations '
              'when relevant. Do not claim access to records or actions. Plain text only.\n%s' %
              ('Arabic' if language == 'ar' else 'English', choices[choices.index(question)]))
    for attempt in range(2):
        text, error = _request(secret, prompt)
        if attempt or error not in ('timeout', 'transport', 'temporary', 'incomplete'):
            return text, error
        time.sleep(1)


def _request(secret, prompt):
    connection = http.client.HTTPSConnection(HOST, timeout=25)
    try:
        body = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {'maxOutputTokens': 1024}}
        connection.request('POST', PATH, body=json.dumps(body).encode(),
                           headers={'x-goog-api-key': secret, 'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            if response.status in (500, 502, 503, 504):
                return '', 'temporary'
            return '', 'rate_limited' if response.status == 429 else 'connection'
        candidate = json.loads(response.read(65536))['candidates'][0]
        if candidate.get('finishReason') == 'MAX_TOKENS':
            return '', 'incomplete'
        if candidate.get('finishReason') == 'STOP':
            text = ''.join(p.get('text', '') for p in candidate['content']['parts'] if not p.get('thought'))
            if text.strip():
                return text.strip(), ''
    except TimeoutError:
        return '', 'timeout'
    except (http.client.HTTPException, OSError):
        return '', 'transport'
    except (KeyError, ValueError, IndexError, TypeError, AttributeError):
        pass  # Never log the request, headers or response body.
    finally:
        connection.close()
    return '', 'connection'
