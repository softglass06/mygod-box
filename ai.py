"""可选的 OpenAI 兼容大模型接入（默认 DeepSeek）。

只做两件事：
1. 神谕解析：把玩家的一句话翻成结构化意图字段，缺什么留空，由本地追问。
2. 人物心语：只给被关注者写心情与内心独白。
所有请求失败都静默降级到本地规则，不影响世界推演。
"""
import json
import os
import re
import urllib.request
from urllib.parse import urlsplit
import urllib.error

DEFAULT_BASE = 'https://api.deepseek.com'
DEFAULT_MODEL = 'deepseek-flash'

INTERPRET_PROMPT = """你是文字游戏《神说》的神谕解析器。玩家是造物者，你只负责理解玩家的一句话，输出结构化字段；不要执行，不要补全没说的内容。

可用权柄 action 与字段：
- twist_love：扭曲某人对另一人的爱。字段 person（被改的人）、target（爱上的人）、layer（情感/意志/认知/记忆/因果/概念 之一；原话没指定就留空）。
- resurrect：复活死者。字段 person。
- build_altar：建立祭坛。字段 place（营地旁/河边/林边 之一；原话没指定就留空）。
- bless：赐福。字段 person、ability（长寿/丰产/医术/先知/通感/金石手 之一；原话没说具体哪一种就留空）。
- harvest：让营地土地丰收（原话没指定地点时用这个）。
- rain：降雨、甘霖、解除旱灾。
- disaster：降下天灾。字段 disaster（洪水/旱灾/瘟疫 之一；原话只说“降下天灾”“惩罚他们”而没指明哪一种时留空）。
- terraform：改天换地。字段 shape（拔山/引水成湖/育林 之一；没指明就留空）、place（营地旁/河边/林边 之一；没说就留空）。“造山/移山/拔山”→“拔山”；“造湖/引水/河道改道”→“引水成湖”；“种出一片树林”→“育林”。
- unknown：不属于以上权柄（创造新物种、转世、改变历史、操纵神明自己、让死人爱上谁等），在 note 用一句中文说明。

规则：
1. 只提取原话明确出现的信息。没说的一律输出空字符串，让系统去追问，绝不猜测。
2. person / target 必须是给出的人物名单里的名字。指代不明（如“她”“那个女人”“那个寡妇”）就留空。
3. “让XX爱上YY”“让XX变心爱上YY”“把XX的心扭向YY”都归为 twist_love；“让XX爱上别人”“让XX移情别恋”只填 person，target 留空。
4. 原话里的层次词（情感/认知/记忆/因果/概念）填进 layer。
5. 原话只是纯粹的愤怒发泄、没有指明要做什么（如“我不爽”）时用 unknown，并在 note 里反问。
6. 只输出一个 JSON 对象，格式：
{"action":"","person":"","target":"","layer":"","ability":"","message":"","place":"","disaster":"","shape":"","note":""}"""

MONOLOGUE_PROMPT = """你是文字游戏《神说》里人物内心独白的撰写者。根据给出的虚构人物资料，用第一人称写 30~70 字的中文心语，并给出两到四个字的当前心情。

要求：
1. 只使用资料里给出的人物、关系和记忆，不新增人名、事件或数字。
2. 这是人物自己的内心，不要提“玩家”“AI”“系统”“设定”。
3. 若人物不知道自己的情感被扭曲，就不要点破，只写心动、困惑、矛盾或疏远。
4. 若人物知道（twists 里 aware 为 true），可以写“这份心动不是我自己长出来的”一类的挣扎。
5. 只输出一个 JSON 对象：{"mood":"平静","thought":"……"}"""


def _parse_json(text):
    if not isinstance(text, str):
        return None
    s = text.strip()
    if s.startswith('```'):
        s = re.sub(r'^```[a-zA-Z]*\s*', '', s)
        s = re.sub(r'\s*```$', '', s).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    a, b = s.find('{'), s.rfind('}')
    if a != -1 and b > a:
        try:
            obj = json.loads(s[a:b + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


class AI:
    def __init__(self, config_path):
        self.path = config_path
        self.base_url = os.environ.get('SHENSHUO_AI_BASE', '').strip() or DEFAULT_BASE
        self.model = os.environ.get('SHENSHUO_AI_MODEL', '').strip() or DEFAULT_MODEL
        self.key = (os.environ.get('SHENSHUO_AI_KEY') or os.environ.get('DEEPSEEK_API_KEY') or '').strip()
        self.enabled = True
        self.calls = 0
        self.last_error = ''
        if os.path.isfile(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if data.get('base_url'):
                        self.base_url = str(data['base_url']).strip()
                    if data.get('model'):
                        self.model = str(data['model']).strip()
                    if 'key' in data:
                        self.key = str(data.get('key') or '').strip()
                    if 'enabled' in data:
                        self.enabled = bool(data['enabled'])
            except Exception:
                pass

    def configured(self):
        return bool(self.enabled and self.key)

    def status(self):
        return {
            'enabled': self.configured(),
            'switchedOn': self.enabled,
            'hasKey': bool(self.key),
            'baseUrl': self.base_url,
            'model': self.model,
            'calls': self.calls,
            'lastError': self.last_error,
        }

    def configure(self, data):
        if not isinstance(data, dict):
            raise ValueError('设置格式不对。')
        base = str(data.get('base_url') or DEFAULT_BASE).strip().rstrip('/')
        if not (base.startswith('http://') or base.startswith('https://')):
            raise ValueError('接口地址需要以 http:// 或 https:// 开头。')
        model = str(data.get('model') or DEFAULT_MODEL).strip()[:80]
        if not model:
            raise ValueError('模型名不能为空。')
        key = data.get('key')
        if data.get('clear_key'):
            self.key = ''
        elif isinstance(key, str) and key.strip():
            value=re.sub(r'^Bearer +','',key.strip(),flags=re.I)
            if not value.isascii() or not value.isprintable() or ' ' in value:
                raise ValueError('密钥含空格、换行或非英文字符，请检查粘贴内容。')
            self.key = value
        elif self.key and (urlsplit(base).scheme,urlsplit(base).netloc)!=(urlsplit(self.base_url).scheme,urlsplit(self.base_url).netloc):
            raise ValueError('更换接口主机时请重新输入该服务的密钥。')
        self.base_url = base
        self.model = model
        self.enabled = bool(data.get('enabled', True))
        self.last_error = ''
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'base_url': self.base_url, 'model': self.model, 'key': self.key, 'enabled': self.enabled},
                      f, ensure_ascii=False, indent=2)
        return self.status()

    def _endpoint(self):
        b = self.base_url.rstrip('/')
        if b.endswith('/chat/completions'):
            return b
        if b.endswith('/v1'):
            return b + '/chat/completions'
        return b + '/chat/completions'

    def chat_json(self, system, payload, max_tokens=600, timeout=28, *, dialogue=False):
        if not self.configured():
            return None
        try:
            content = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
            body = {
                'model': self.model,
                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': content}],
                'temperature': 0.25,
                'max_tokens': max_tokens,
                'stream': False,
            }
            if self.base_url.rstrip('/') in ('https://api.deepseek.com','https://api.deepseek.com/v1','https://api.deepseek.com/chat/completions','https://api.deepseek.com/v1/chat/completions') and self.model=='deepseek-flash':
                body['thinking']={'type':'disabled'}
            req = urllib.request.Request(
                self._endpoint(),
                data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
                headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
            class DirectOnly(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args):
                    return None
            with urllib.request.build_opener(DirectOnly).open(req, timeout=timeout) as resp:
                raw = json.loads(resp.read(262144).decode('utf-8', 'replace'))
            self.calls += 1
            self.last_error=''
            msg = raw['choices'][0]['message']['content']
            if dialogue:
                # A line of speech never grants permission to perform an action.
                if raw['choices'][0].get('finish_reason')=='length':
                    self.last_error='台词被截断'
                    return None
                text=(msg or '').strip()
                wrapped=_parse_json(text)
                if wrapped is not None:
                    text=wrapped.get('reply')
                elif text.startswith(('{','[','```','<think>')):
                    text=None
                if isinstance(text,str) and text.strip():
                    return {'reply':text.strip()}
                self.last_error='模型未返回可用台词'
                return None
            obj = _parse_json(msg)
            if obj is None:
                self.last_error = '回复被截断，请检查模型输出限制。' if raw['choices'][0].get('finish_reason')=='length' else '模型没有返回 JSON。'
            return obj
        except urllib.error.HTTPError as exc:
            self.last_error = f'HTTP {exc.code} · '+{400:'请求参数不兼容',401:'密钥无效或已失效',402:'余额不足',403:'请求被拒绝',404:'请核对接口路径与模型名',422:'模型不支持当前参数',429:'调用过于频繁'}.get(exc.code,'服务请求失败')
            return None
        except Exception as exc:
            self.last_error = '连接超时，请检查网络和代理。' if isinstance(getattr(exc,'reason',exc), TimeoutError) else '网络或响应异常 · '+type(getattr(exc,'reason',exc)).__name__
            return None

    def interpret(self, text, context):
        return self.chat_json(INTERPRET_PROMPT, {'sentence': text, **context}, max_tokens=400)

    def monologue(self, context):
        return self.chat_json(MONOLOGUE_PROMPT, context, max_tokens=300, timeout=24)
