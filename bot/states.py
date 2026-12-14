from aiogram.fsm.state import State, StatesGroup


class AddCert(StatesGroup):
    p12 = State()
    password = State()
    prov = State()


class CheckCert(StatesGroup):
    p12 = State()
    password = State()


class SignFlow(StatesGroup):
    options = State()
    bundleid = State()
    ipa = State()
