"""Local stub of the genlayer runtime for PAGEBOND unit tests.

Simulates sender/value/datetime, TreeMap storage, scripted
gl.nondet.web.get responses (each consensus judgement consumes two:
leader + validator) and GEN transfers (recorded, with an optional
re-entrancy hook fired during emit_transfer).
"""
import sys
import types
from datetime import datetime, timezone


class UserError(Exception):
    pass


class Return:
    def __init__(self, calldata):
        self.calldata = calldata


class Address:
    def __init__(self, value):
        text = str(value).strip().lower()
        if not text.startswith("0x") or len(text) != 42:
            raise ValueError("bad address")
        int(text[2:], 16)
        self.as_hex = text


def u256(value):
    return int(value)


class TreeMap(dict):
    def __class_getitem__(cls, item):
        return cls


class _Message:
    def __init__(self):
        self.sender_address = Address("0x" + "1" * 40)
        self.value = 0


class _VM:
    UserError = UserError
    Return = Return

    @staticmethod
    def run_nondet_unsafe(leader_fn, validator_fn):
        candidate = leader_fn()
        if not validator_fn(Return(candidate)):
            raise UserError("validator disagreement")
        return candidate


class WebResponse:
    def __init__(self, body=b"", status=200, final_url=None):
        self.body = body
        self.status = status
        if final_url is not None:
            self.final_url = final_url


class _Web:
    responses = []   # queue of WebResponse or Exception instances

    @classmethod
    def get(cls, url, headers=None):
        if not cls.responses:
            raise AssertionError("no stubbed web response queued")
        item = cls.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _Nondet:
    web = _Web
    llm_responses = []   # queue of dicts returned by exec_prompt
    llm_prompts = []     # every prompt seen, for injection assertions

    @classmethod
    def exec_prompt(cls, prompt, response_format=None):
        cls.llm_prompts.append(prompt)
        if not cls.llm_responses:
            raise AssertionError("no stubbed LLM response queued")
        item = cls.llm_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _Write:
    def __call__(self, fn):
        return fn

    @staticmethod
    def payable(fn):
        return fn


class _Public:
    write = _Write()

    @staticmethod
    def view(fn):
        return fn


class _Evm:
    @staticmethod
    def contract_interface(cls):
        class _Proxy:
            transfers = []
            on_transfer = None

            def __init__(self, recipient):
                self.recipient = recipient

            def emit_transfer(self, value=0):
                _Proxy.transfers.append((self.recipient.as_hex, int(value)))
                if _Proxy.on_transfer is not None:
                    _Proxy.on_transfer(self.recipient.as_hex, int(value))

        return _Proxy


class Contract:
    pass


def install():
    mod = types.ModuleType("genlayer")
    gl = types.SimpleNamespace()
    gl.Contract = Contract
    gl.public = _Public
    gl.vm = _VM
    gl.nondet = _Nondet
    gl.evm = _Evm
    gl.message = _Message()
    gl.message_raw = {}
    mod.gl = gl
    mod.Address = Address
    mod.u256 = u256
    mod.TreeMap = TreeMap
    mod.__all__ = ["gl", "Address", "u256", "TreeMap"]
    sys.modules["genlayer"] = mod
    # reset transfer log for the freshly imported contract module
    return gl


def set_sender(gl, address, value=0, now=None):
    gl.message.sender_address = Address(address)
    gl.message.value = int(value)
    if now is not None:
        gl.message_raw = {
            "datetime": datetime.fromtimestamp(
                now, tz=timezone.utc).isoformat()}


def queue_pages(gl, *pages):
    """Queue pages; each judgement pops two copies (leader+validator).

    A page may be bytes/str body, a WebResponse, or an Exception.
    """
    gl.nondet.web.responses = []
    for page in pages:
        for _ in range(2):
            if isinstance(page, (bytes, str)):
                gl.nondet.web.responses.append(WebResponse(body=page))
            elif isinstance(page, Exception):
                gl.nondet.web.responses.append(type(page)(str(page)))
            else:
                gl.nondet.web.responses.append(
                    WebResponse(body=page.body, status=page.status,
                                final_url=getattr(page, "final_url", None)))


def _as_web(page):
    if isinstance(page, (bytes, str)):
        return WebResponse(body=page)
    if isinstance(page, Exception):
        return type(page)(str(page))
    return WebResponse(body=page.body, status=page.status,
                       final_url=getattr(page, "final_url", None))


def queue_judgement(gl, page, llm):
    """Queue one consensus judgement: leader fetch+prompt, then the
    validator re-fetch+re-prompt. llm may be one dict (both agree) or a
    (leader_dict, validator_dict) pair. If page is an exception /
    error response the contract never calls the LLM, so llm may be
    None and nothing is queued for exec_prompt."""
    gl.nondet.web.responses = [_as_web(page), _as_web(page)]
    if llm is None:
        gl.nondet.llm_responses = []
    elif isinstance(llm, tuple):
        gl.nondet.llm_responses = [llm[0], llm[1]]
    else:
        gl.nondet.llm_responses = [llm, llm] if isinstance(llm, Exception) else [dict(llm), dict(llm)]
    gl.nondet.llm_prompts = []
