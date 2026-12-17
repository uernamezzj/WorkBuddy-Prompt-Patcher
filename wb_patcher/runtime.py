# -*- coding: utf-8 -*-
"""共享运行时状态、常量桥接与门面回调代理（保持对外 monkeypatch 100% 兼容）。"""

PATCHER_VERSION = "v4.2"

_FACADE = None

_FALLBACK_STATE = {
    "DRY_RUN": False,
    "VERBOSE_OUTPUT": False,
    "V35_REPORT": [],
    "V35_RAILS": [],
    "WRITE_ERRORS": [],
}


def register_facade(facade_ns):
    """注册 batch_patch_prompts 门面模块或 globals() 字典（兼容 importlib.exec_module 不写 sys.modules 的加载方式）。"""
    global _FACADE
    _FACADE = facade_ns


def get_facade():
    return _FACADE


def get_attr(name, default=None):
    if _FACADE is not None:
        if isinstance(_FACADE, dict):
            return _FACADE.get(name, _FALLBACK_STATE.get(name, default))
        if hasattr(_FACADE, name):
            return getattr(_FACADE, name)
    return _FALLBACK_STATE.get(name, default)


def set_attr(name, value):
    if _FACADE is not None:
        if isinstance(_FACADE, dict):
            _FACADE[name] = value
        else:
            setattr(_FACADE, name, value)
    if name in _FALLBACK_STATE:
        _FALLBACK_STATE[name] = value


def call_hook(name, default_fn, *args, **kwargs):
    """优先调用门面模块上的同名函数（兼容测试脚本对 bpp_mod.* 的 monkeypatch）。"""
    if _FACADE is not None:
        fn = _FACADE.get(name) if isinstance(_FACADE, dict) else getattr(_FACADE, name, None)
        if callable(fn) and getattr(fn, "__wb_facade_wrapper__", None) is not False and fn is not default_fn:
            return fn(*args, **kwargs)
    return default_fn(*args, **kwargs)


def is_dry_run():
    return bool(get_attr("DRY_RUN", False))


def is_verbose():
    return bool(get_attr("VERBOSE_OUTPUT", False))


def get_report_list():
    lst = get_attr("V35_REPORT")
    if isinstance(lst, list):
        return lst
    return _FALLBACK_STATE["V35_REPORT"]


def get_rails_list():
    lst = get_attr("V35_RAILS")
    if isinstance(lst, list):
        return lst
    return _FALLBACK_STATE["V35_RAILS"]


def set_rails_list(rails):
    set_attr("V35_RAILS", rails)


def get_write_errors():
    lst = get_attr("WRITE_ERRORS")
    if isinstance(lst, list):
        return lst
    return _FALLBACK_STATE["WRITE_ERRORS"]


def record_detail(layer, item, ok, note=""):
    get_report_list().append({
        "layer": layer,
        "item": str(item),
        "ok": bool(ok),
        "note": note,
    })


def record_write_error(layer, item, error):
    get_write_errors().append({
        "layer": layer,
        "item": str(item),
        "error": str(error),
    })
