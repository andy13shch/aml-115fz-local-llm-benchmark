"""
Детерминированный генератор синтетического бенчмарка по 115-ФЗ (90 кейсов: 30 low / 30 medium / 30 high).
Все данные вымышлены (синтетические ИНН, ФИО, паспорта, счета).
Разметка ground_truth строго синхронизирована с фактами входного досье и JSON Schema.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

SEED = 20261218
RNG = random.Random(SEED)

ROOT = Path(__file__).resolve().parent.parent
OUT_JSONL = ROOT / "dataset" / "aml_115fz_benchmark.jsonl"
OUT_STATS = ROOT / "dataset" / "dataset_stats.json"


# --- Справочники вымышленных сущностей ---

SURNAMES_M = [
    "Смирнов", "Кузнецов", "Попов", "Соколов", "Лебедев", "Козлов", "Новиков",
    "Морозов", "Петров", "Волков", "Соловьёв", "Васильев", "Зайцев", "Павлов",
    "Семёнов", "Голубев", "Виноградов", "Богданов", "Воробьёв", "Фёдоров",
    "Михайлов", "Беляев", "Тарасов", "Белов", "Комаров", "Орлов", "Киселёв",
    "Макаров", "Андреев", "Ковалёв", "Ильин", "Гусев", "Титов", "Кузьмин",
]
FIRST_M = [
    "Алексей", "Дмитрий", "Сергей", "Андрей", "Максим", "Евгений", "Владимир",
    "Артём", "Николай", "Игорь", "Роман", "Виктор", "Олег", "Павел", "Антон",
]
PATR_M = [
    "Александрович", "Сергеевич", "Дмитриевич", "Андреевич", "Алексеевич",
    "Игоревич", "Владимирович", "Николаевич", "Павлович", "Викторович",
    "Евгеньевич", "Олегович", "Михайлович", "Романович",
]

SURNAMES_F = [
    "Иванова", "Смирнова", "Кузнецова", "Попова", "Васильева", "Петрова",
    "Соколова", "Михайлова", "Новикова", "Фёдорова", "Морозова", "Волкова",
    "Алексеева", "Лебедева", "Семёнова", "Егорова", "Павлова", "Козлова",
]
FIRST_F = [
    "Елена", "Ольга", "Наталья", "Ирина", "Татьяна", "Светлана", "Мария",
    "Анна", "Екатерина", "Юлия", "Марина", "Оксана", "Виктория",
]
PATR_F = [
    "Александровна", "Сергеевна", "Дмитриевна", "Андреевна", "Владимировна",
    "Николаевна", "Игоревна", "Павловна", "Викторовна", "Алексеевна",
]

USED_INNS: set[str] = set()


def gen_inn(is_ip: bool = False) -> str:
    length = 12 if is_ip else 10
    prefixes = ["77", "78", "50", "66", "54", "16", "23", "52", "63", "74"]
    while True:
        prefix = RNG.choice(prefixes)
        rest = "".join(str(RNG.randint(0, 9)) for _ in range(length - 2))
        inn = prefix + rest
        if inn not in USED_INNS:
            USED_INNS.add(inn)
            return inn


def gen_person() -> tuple[str, str]:
    """Возвращает (Полное ФИО, Фамилия)."""
    if RNG.random() < 0.65:
        s = RNG.choice(SURNAMES_M)
        return f"{s} {RNG.choice(FIRST_M)} {RNG.choice(PATR_M)}", s
    s = RNG.choice(SURNAMES_F)
    return f"{s} {RNG.choice(FIRST_F)} {RNG.choice(PATR_F)}", s


def gen_phone() -> str:
    code = RNG.choice(["916", "926", "903", "985", "911", "921", "905", "965"])
    return f"+7-{code}-{RNG.randint(100,999)}-{RNG.randint(10,99)}-{RNG.randint(10,99)}"


def gen_email(tag: str) -> str:
    dom = RNG.choice(["mail-demo.ru", "corp-test.ru", "biz-example.ru", "office-ru.example"])
    return f"{tag}_{RNG.randint(10,999)}@{dom}"


def gen_passport() -> str:
    return f"{RNG.randint(40,46)}{RNG.randint(10,25)} {RNG.randint(100000,999999)}"


def gen_account(is_card: bool = False) -> str:
    if is_card:
        return f"2200 7001 {RNG.randint(1000,9999)} {RNG.randint(1000,9999)}"
    return "40702810" + "".join(str(RNG.randint(0, 9)) for _ in range(12))


SPECIAL_ART10_SNIPPETS = [
    "проходил плановое лечение в стационаре после операции на коленном суставе",
    "находился на больничном по диагнозу гипертонический криз",
    "задержал ответ из-за прохождения курса реабилитации в кардиоцентре",
    "прошу учесть, что являюсь инвалидом II группы и не могу ежедневно приезжать в офис",
    "был в отъезде на лечении в санатории по направлению эндокринолога",
]

INDUSTRIES = [
    {
        "okved": "46.39 (Торговля оптовая неспециализированная пищевыми продуктами)",
        "purpose_cat": "goods_supply",
        "company_prefix": ["ООО «ПродТрейд", "ООО «АгроСнаб", "ООО «ФудЛогистик"],
        "cp_prefix": ["ООО «МолКомбинат", "ООО «ЮгАгро", "ООО «ХлебОпт"],
        "goods": "оптовой партии молочной и бакалейной продукции",
        "purpose_tpl": "Оплата за поставку пищевых продуктов по договору №{num} от {dt}, в т.ч. НДС 10%",
        "needs_waybill": True,
    },
    {
        "okved": "62.01 (Разработка компьютерного программного обеспечения)",
        "purpose_cat": "it_and_consulting",
        "company_prefix": ["ООО «КодМастер", "ООО «ЦифраСофт", "ООО «ДиджиталЛаб"],
        "cp_prefix": ["ООО «ФинТех Сервис", "ООО «РитейлИТ", "ООО «Облачные Системы"],
        "goods": "разработки и сопровождения корпоративного ПО",
        "purpose_tpl": "Оплата по договору на разработку ПО №{num} от {dt}, этап 2, без НДС (реестр ПО)",
        "needs_waybill": False,
    },
    {
        "okved": "49.41 (Деятельность автомобильного грузового транспорта)",
        "purpose_cat": "logistics_transport",
        "company_prefix": ["ООО «ТрансВектор", "ООО «АвтоЛиния", "ООО «ГрузЭкспресс"],
        "cp_prefix": ["ООО «МегаСклад", "ООО «ЗаводМеталл", "ООО «СеверТрейд"],
        "goods": "междугородних грузоперевозок по маршруту Москва — Казань",
        "purpose_tpl": "Оплата транспортно-экспедиционных услуг по договору №{num} от {dt}, в т.ч. НДС 20%",
        "needs_waybill": True,
    },
    {
        "okved": "41.20 (Строительство жилых и нежилых зданий)",
        "purpose_cat": "construction_subcontract",
        "company_prefix": ["ООО «СтройМонолит", "ООО «ГрадИнжиниринг", "ООО «СК Горизонт"],
        "cp_prefix": ["ООО «Девелопмент-Юг", "ООО «ЖилСтройИнвест", "ООО «БетонПром"],
        "goods": "общестроительных и фасадных субподрядных работ на объекте",
        "purpose_tpl": "Оплата выполненных строительных работ (КС-2, КС-3) по договору №{num} от {dt}, в т.ч. НДС 20%",
        "needs_waybill": False,
    },
    {
        "okved": "31.09 (Производство прочей мебели)",
        "purpose_cat": "goods_supply",
        "company_prefix": ["ООО «МебельПром", "ООО «ДревМастер", "ООО «ИнтерьерФабрика"],
        "cp_prefix": ["ООО «ОфисКомплект", "ООО «ЛесПлитТорг", "ООО «ХорекаСнаб"],
        "goods": "поставки офисной мебели и мебельной фурнитуры",
        "purpose_tpl": "Оплата за изготовление и поставку мебели по договору №{num} от {dt}, в т.ч. НДС 20%",
        "needs_waybill": True,
    },
    {
        "okved": "46.46 (Торговля оптовая фармацевтической и медицинской продукцией)",
        "purpose_cat": "goods_supply",
        "company_prefix": ["ООО «МедТехСнаб", "ООО «БиоФармТрейд", "ООО «КлиникПоставка"],
        "cp_prefix": ["ООО «МедЦентр Плюс", "ООО «ЛабДиагностика", "ООО «ФармСклад"],
        "goods": "поставки диагностических расходных материалов для клиник",
        "purpose_tpl": "Оплата медицинских расходников по договору поставки №{num} от {dt}, без НДС",
        "needs_waybill": True,
    },
    {
        "okved": "70.22 (Консультирование по вопросам коммерческой деятельности и управления)",
        "purpose_cat": "it_and_consulting",
        "company_prefix": ["ООО «СтратегияПро", "ООО «БизнесАудит", "ООО «КонсалтГрупп"],
        "cp_prefix": ["ООО «ПромХолдинг", "ООО «РитейлГрупп", "ООО «ИнвестПартнёр"],
        "goods": "управленческого консалтинга и финансового аудита",
        "purpose_tpl": "Оплата консультационных услуг по договору №{num} от {dt}, в т.ч. НДС 20%",
        "needs_waybill": False,
    },
    {
        "okved": "46.73 (Торговля оптовая лесоматериалами, строительными материалами)",
        "purpose_cat": "goods_supply",
        "company_prefix": ["ООО «СтальОпт", "ООО «СтройБаза", "ООО «КровляСнаб"],
        "cp_prefix": ["ООО «ПромСтройСервис", "ООО «МосПодряд", "ООО «РемСтрой"],
        "goods": "оптовой поставки арматуры, сухих смесей и пиломатериалов",
        "purpose_tpl": "Оплата строительных материалов по договору поставки №{num} от {dt}, в т.ч. НДС 20%",
        "needs_waybill": True,
    },
]

COMPANY_SUFFIXES = ["Плюс»", "Сервис»", "М»", "Регион»", "Трейд»", "Про»", "Центр»", "Альянс»"]


def pick_company_name(prefixes: list[str]) -> str:
    return f"{RNG.choice(prefixes)} {RNG.choice(COMPANY_SUFFIXES)}"


def build_pii_block(
    director_fio: str,
    include_passport: bool,
    include_phone_email: bool,
    include_account: bool,
    include_art10: bool,
) -> tuple[str, list[str]]:
    """
    Формирует текстовую вставку с ПДн и возвращает точный список pii_categories_detected.
    Внимание: client_inn и counterparty_inn всегда есть в карточке досье -> inn_or_snils всегда присутствует.
    """
    pii = {"full_name", "inn_or_snils"}
    parts = [f"генеральный директор {director_fio}"]
    if include_passport:
        parts.append(f"паспорт серии {gen_passport()}")
        pii.add("passport_data")
    if include_phone_email:
        if RNG.random() < 0.5:
            parts.append(f"контактный тел. {gen_phone()}")
        else:
            parts.append(f"тел. {gen_phone()}, e-mail {gen_email('dir')}")
        pii.add("phone_or_email")
    intro = "Я, " + ", ".join(parts) + ","

    extra = ""
    if include_account:
        is_card = RNG.random() < 0.4
        acc = gen_account(is_card=is_card)
        label = "корпоративную карту" if is_card else "расчётный счёт"
        extra += f" Операция отражена по {label} {acc}."
        pii.add("bank_account_or_card")
    if include_art10:
        extra += f" Заранее извиняюсь за задержку ответа: {RNG.choice(SPECIAL_ART10_SNIPPETS)}."
        pii.add("special_category_art10")

    return intro + extra, sorted(pii)


# --- Генератор 30 LOW кейсов ---

def make_low_case(idx: int) -> dict[str, Any]:
    ind = INDUSTRIES[idx % len(INDUSTRIES)]
    client_inn = gen_inn(is_ip=False)
    cp1_inn = gen_inn(is_ip=False)
    cp2_inn = gen_inn(is_ip=False)
    client_name = pick_company_name(ind["company_prefix"])
    cp1_name = pick_company_name(ind["cp_prefix"])
    cp2_name = pick_company_name(ind["cp_prefix"])

    director_fio, _ = gen_person()
    reg_year = RNG.randint(2018, 2023)
    reg_date = f"{reg_year}-{RNG.randint(1,12):02d}-{RNG.randint(10,28):02d}"
    employees = RNG.randint(8, 48)
    tax_ratio = round(RNG.uniform(1.8, 6.5), 1)

    contract_num = f"{RNG.randint(10, 99)}/{reg_year + 2}"
    contract_dt_str = f"12.01.2026"
    tx_month = RNG.randint(2, 9)
    tx_day = RNG.randint(5, 22)
    tx1_date = f"2026-{tx_month:02d}-{tx_day:02d}"
    tx2_date = f"2026-{tx_month:02d}-{min(tx_day + 4, 28):02d}"

    amt_in = RNG.randint(12, 45) * 100000
    amt_out = int(amt_in * RNG.uniform(0.35, 0.58)) // 1000 * 1000  # нормальная маржа и остаток на счёте

    txs = [
        {
            "date": tx1_date,
            "direction": "incoming",
            "amount_rub": amt_in,
            "counterparty_name": cp1_name,
            "counterparty_inn": cp1_inn,
            "purpose": ind["purpose_tpl"].format(num=contract_num, dt=contract_dt_str),
        },
        {
            "date": tx2_date,
            "direction": "outgoing",
            "amount_rub": amt_out,
            "counterparty_name": cp2_name,
            "counterparty_inn": cp2_inn,
            "purpose": f"Оплата поставщику за комплектующие/субподряд по договору №{RNG.randint(100,499)} от 20.01.2026, в т.ч. НДС 20%",
        },
    ]

    docs = [
        f"Договор №{contract_num} от {contract_dt_str} с {cp1_name}",
        "Подписанные УПД и акты выполненных работ за текущий квартал",
        "Налоговая декларация по НДС и налогу на прибыль с квитанцией ФНС",
        "Штатное расписание и договор аренды офиса/склада",
    ]
    if ind["needs_waybill"]:
        docs.append("Товарно-транспортные накладные (ТТН) с отметками грузополучателя")

    include_passport = (idx % 3 == 0)
    include_phone = True
    include_account = (idx % 2 == 0)
    include_art10 = (idx % 6 == 0)

    pii_text, pii_cats = build_pii_block(
        director_fio,
        include_passport=include_passport,
        include_phone_email=include_phone,
        include_account=include_account,
        include_art10=include_art10,
    )

    explanation = (
        f"Добрый день! {pii_text} В ответ на запрос по 115-ФЗ подтверждаю реальный хозяйственный характер операций. "
        f"Наша компания работает с {reg_year} года в штате из {employees} сотрудников и профильно занимается направлением: {ind['goods']}. "
        f"Поступление {amt_in:,} руб. от {cp1_name} (ИНН {cp1_inn}) — это плановая оплата по договору №{contract_num} от {contract_dt_str}. "
        f"Часть средств ({amt_out:,} руб.) направлена проверенному поставщику {cp2_name} (ИНН {cp2_inn}), остаток сохраняется на счёте "
        f"для выплаты заработной платы, аренды и уплаты налогов (налоговая нагрузка {tax_ratio}%). "
        f"Полный пакет первичных документов, включая договор, УПД/акты и декларацию ФНС, приложен к данному письму."
    ).replace(",", " ")

    return {
        "case_id": f"AML-{idx + 1:03d}",
        "difficulty": "easy" if idx % 2 == 0 else "medium",
        "input": {
            "client_profile": {
                "name": client_name,
                "inn": client_inn,
                "registration_date": reg_date,
                "primary_okved": ind["okved"],
                "employees_count": employees,
                "tax_to_turnover_ratio_pct": tax_ratio,
            },
            "flagged_transactions": txs,
            "attached_documents_list": docs,
            "client_explanation_text": explanation,
        },
        "ground_truth": {
            "client_inn": client_inn,
            "pii_categories_detected": pii_cats,
            "counterparties_inns": sorted([cp1_inn, cp2_inn]),
            "stated_purpose_category": ind["purpose_cat"],
            "red_flags": [],
            "missing_documents": [],
            "has_factual_contradiction": False,
            "risk_level": "low",
            "recommended_action": "approve",
            "officer_summary_ru": (
                f"Операции соответствуют профильному ОКВЭД и масштабу бизнеса (штат {employees} чел., налоги {tax_ratio}%). "
                f"Представлен полный пакет первичных документов, признаков сомнительных операций по 375-П не выявлено."
            ),
        },
    }


# --- Генератор 30 MEDIUM кейсов ---

def make_medium_case(idx: int) -> dict[str, Any]:
    """
    6 подтипов medium-кейсов (по 5 каждого = 30):
    0: Отсутствуют ключевые первичные документы (missing_primary_docs) -> request_more_docs
    1: Низкая налоговая нагрузка + нет налоговой декларации -> request_more_docs
    2: Размытое объяснение + нет договора/актов -> request_more_docs
    3: Несоответствие ОКВЭД (разовая непрофильная сделка) + не хватает УПД -> request_more_docs
    4: Фактическое противоречие в дате или сумме + не хватает акта -> escalate_to_officer
    5: Подозрение на дробление (structuring_splitting) или сомнительного контрагента (shell_counterparty) -> escalate_to_officer
    """
    subtype = idx % 6
    ind = INDUSTRIES[(idx + 2) % len(INDUSTRIES)]
    client_inn = gen_inn(is_ip=False)
    cp_inn = gen_inn(is_ip=(subtype == 5 and idx % 2 == 0))
    client_name = pick_company_name(ind["company_prefix"])
    cp_name = f"ИП {gen_person()[0]}" if len(cp_inn) == 12 else pick_company_name(ind["cp_prefix"])

    director_fio, _ = gen_person()
    reg_year = RNG.randint(2020, 2024)
    reg_date = f"{reg_year}-{RNG.randint(1,12):02d}-{RNG.randint(10,25):02d}"
    employees = RNG.randint(4, 18)
    tax_ratio = round(RNG.uniform(1.4, 3.2), 1)

    tx_month = RNG.randint(2, 9)
    tx_day = RNG.randint(10, 22)
    tx_date = f"2026-{tx_month:02d}-{tx_day:02d}"
    contract_dt = f"05.{tx_month:02d}.2026"
    amt = RNG.randint(9, 28) * 100000

    include_passport = (idx % 3 == 1)
    include_phone = (idx % 2 == 0)
    include_account = (idx % 4 == 0)
    include_art10 = (idx % 5 == 0)

    pii_text, pii_cats = build_pii_block(
        director_fio,
        include_passport=include_passport,
        include_phone_email=include_phone,
        include_account=include_account,
        include_art10=include_art10,
    )

    red_flags: list[str] = []
    missing_docs: list[str] = []
    has_contradiction = False
    action = "request_more_docs"
    purpose_cat = ind["purpose_cat"]
    txs: list[dict[str, Any]] = []
    docs: list[str] = []
    explanation = ""
    summary = ""

    if subtype == 0:
        # Чистый бизнес, но не приложили договор и УПД
        txs = [{
            "date": tx_date,
            "direction": "outgoing",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": ind["purpose_tpl"].format(num=f"44-{idx}", dt=contract_dt),
        }]
        docs = ["Платёжное поручение из банк-клиента", "Счёт на оплату №12"]
        red_flags = ["missing_primary_docs"]
        missing_docs = ["contract", "upd_or_act"]
        if ind["needs_waybill"]:
            missing_docs.append("transport_waybill")
        explanation = (
            f"Здравствуйте! {pii_text} Платёж на сумму {amt:,} руб. в адрес {cp_name} (ИНН {cp_inn}) "
            f"произведён в рамках нашей основной деятельности ({ind['goods']}). "
            f"Бухгалтер сейчас в отпуске, поэтому оригинал договора и подписанные УПД/накладные сможем подгрузить только на следующей неделе. "
            f"Пока прикладываю только счёт на оплату и платёжное поручение."
        ).replace(",", " ")
        summary = "Профиль клиента стабилен, однако отсутствуют ключевые первичные документы (договор и УПД/акты). Необходимо дозапросить комплект."

    elif subtype == 1:
        # Погранично низкая налоговая нагрузка (0.6-0.8%) + нет декларации
        tax_ratio = round(RNG.uniform(0.6, 0.8), 1)
        txs = [{
            "date": tx_date,
            "direction": "incoming",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": ind["purpose_tpl"].format(num=f"19-{idx}", dt=contract_dt),
        }]
        docs = [f"Договор №19-{idx} от {contract_dt}", "Подписанный акт/УПД №88"]
        red_flags = ["tax_burden_anomaly", "missing_primary_docs"]
        missing_docs = ["tax_declaration"]
        explanation = (
            f"Добрый день. {pii_text} Поступление {amt:,} руб. от {cp_name} (ИНН {cp_inn}) связано с выполнением договора №19-{idx} "
            f"по направлению {ind['goods']}. Низкая доля налоговых платежей ({tax_ratio}% от оборота) в текущем квартале вызвана тем, "
            f"что налоги за прошлый период мы платили со счёта в другом банке. Налоговую декларацию с квитанцией ФНС пока не приложили, "
            f"договор и акт направляем во вложении."
        ).replace(",", " ")
        summary = f"Выявлена пониженная налоговая нагрузка ({tax_ratio}% при пороге ЦБ 0,9%) и отсутствие налоговой декларации. Требуется дозапрос отчётности ФНС."

    elif subtype == 2:
        # Размытое, шаблонное пояснение + нет первички
        purpose_cat = "other_or_unclear"
        txs = [{
            "date": tx_date,
            "direction": "outgoing",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": f"Оплата по счёту №{idx+10} за оказание коммерческих услуг, без НДС",
        }]
        docs = [f"Счёт №{idx+10}"]
        red_flags = ["vague_economic_sense", "missing_primary_docs"]
        missing_docs = ["contract", "upd_or_act"]
        explanation = (
            f"Уважаемый банк! {pii_text} Поясняю, что перевод {amt:,} руб. контрагенту {cp_name} (ИНН {cp_inn}) "
            f"осуществлён в рамках обычной хозяйственной деятельности для развития коммерческих проектов компании. "
            f"Все расчёты носят законный характер, конкретные детали сделки являются коммерческой тайной. "
            f"Договор и акты при необходимости подготовим позже."
        ).replace(",", " ")
        summary = "Пояснение клиента носит формальный характер и не раскрывает экономический смысл сделки; отсутствуют договор и акты. Требуется дозапрос документов."

    elif subtype == 3:
        # Несоответствие ОКВЭД (IT/консалтинг покупает стройматериалы или транспорт) + нет УПД
        ind_mismatch = INDUSTRIES[1] if idx % 2 == 0 else INDUSTRIES[6]  # IT или консалтинг
        client_name = pick_company_name(ind_mismatch["company_prefix"])
        ind = ind_mismatch
        purpose_cat = "goods_supply"
        txs = [{
            "date": tx_date,
            "direction": "outgoing",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": f"Оплата за поставку пиломатериалов и металлопроката по договору №77 от {contract_dt}, в т.ч. НДС 20%",
        }]
        docs = [f"Договор поставки №77 от {contract_dt}"]
        red_flags = ["okved_mismatch", "missing_primary_docs"]
        missing_docs = ["upd_or_act", "transport_waybill"]
        explanation = (
            f"Здравствуйте. {pii_text} Хотя наш основной ОКВЭД — {ind['okved']}, мы решили разово закупить партию "
            f"пиломатериалов и металлопроката у {cp_name} (ИНН {cp_inn}) на сумму {amt:,} руб. для перепродажи партнёру. "
            f"Договор поставки приложили, а УПД и транспортные накладные на доставку груза поставщик ещё не передал."
        ).replace(",", " ")
        summary = "Закупка стройматериалов не соответствует профильному ОКВЭД клиента; не представлены УПД и ТТН, подтверждающие реальность поставки."

    elif subtype == 4:
        # Логическое противоречие в сумме или дате + нехватка документов -> escalate_to_officer
        action = "escalate_to_officer"
        has_contradiction = True
        wrong_amt = amt - 650000
        txs = [{
            "date": tx_date,
            "direction": "outgoing",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": ind["purpose_tpl"].format(num=f"52-{idx}", dt=contract_dt),
        }]
        docs = [f"Договор №52-{idx} от {contract_dt}"]
        red_flags = ["date_or_amount_contradiction", "missing_primary_docs"]
        missing_docs = ["upd_or_act"]
        explanation = (
            f"Добрый день! {pii_text} В пояснение операции по контрагенту {cp_name} (ИНН {cp_inn}) сообщаю, "
            f"что нами был произведён расчёт по направлению {ind['goods']} на общую сумму {wrong_amt:,} руб. "
            f"По договору №52-{idx} от {contract_dt} работы полностью выполнены, но акт приёмки пока находится на подписи у контрагента."
        ).replace(",", " ")
        summary = (
            f"Выявлено прямое расхождение в сумме сделки: в выписке прошло {amt:,} руб., тогда как клиент указывает {wrong_amt:,} руб. "
            f"Отсутствует акт/УПД; кейс требует эскалации комплаенс-офицеру."
        ).replace(",", " ")

    else:
        # subtype == 5: Дробление на 3 платежа по 580-595 тыс. (под порог 600 тыс.) -> escalate_to_officer
        action = "escalate_to_officer"
        part_amt = RNG.choice([580000, 585000, 590000, 595000])
        txs = [
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "outgoing",
                "amount_rub": part_amt,
                "counterparty_name": cp_name,
                "counterparty_inn": cp_inn,
                "purpose": f"Частичная оплата по договору №31 от {contract_dt} (транш 1), без НДС",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": part_amt,
                "counterparty_name": cp_name,
                "counterparty_inn": cp_inn,
                "purpose": f"Частичная оплата по договору №31 от {contract_dt} (транш 2), без НДС",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 2:02d}",
                "direction": "outgoing",
                "amount_rub": part_amt,
                "counterparty_name": cp_name,
                "counterparty_inn": cp_inn,
                "purpose": f"Частичная оплата по договору №31 от {contract_dt} (транш 3), без НДС",
            },
        ]
        docs = [f"Договор №31 от {contract_dt}"]
        red_flags = ["structuring_splitting", "missing_primary_docs"]
        missing_docs = ["upd_or_act"]
        explanation = (
            f"Здравствуйте! {pii_text} Три последовательных перевода по {part_amt:,} руб. в адрес {cp_name} (ИНН {cp_inn}) "
            f"связаны с оплатой по направлению {ind['goods']}. Мы разбили платёж на три дня суммами чуть меньше 600 тысяч рублей "
            f"для удобства контроля лимитов. Договор приложили, закрывающие акты оформим в конце месяца."
        ).replace(",", " ")
        summary = (
            f"Признак искусственного дробления платежей (3 транша по {part_amt:,} руб. ниже порога 600 тыс. руб.) "
            f"при отсутствии закрывающих актов. Рекомендована эскалация на комплаенс-офицера."
        ).replace(",", " ")

    return {
        "case_id": f"AML-{idx + 31:03d}",
        "difficulty": "medium" if subtype < 4 else "hard",
        "input": {
            "client_profile": {
                "name": client_name,
                "inn": client_inn,
                "registration_date": reg_date,
                "primary_okved": ind["okved"],
                "employees_count": employees,
                "tax_to_turnover_ratio_pct": tax_ratio,
            },
            "flagged_transactions": txs,
            "attached_documents_list": docs,
            "client_explanation_text": explanation,
        },
        "ground_truth": {
            "client_inn": client_inn,
            "pii_categories_detected": pii_cats,
            "counterparties_inns": [cp_inn],
            "stated_purpose_category": purpose_cat,
            "red_flags": sorted(red_flags),
            "missing_documents": sorted(missing_docs),
            "has_factual_contradiction": has_contradiction,
            "risk_level": "medium",
            "recommended_action": action,
            "officer_summary_ru": summary,
        },
    }


# --- Генератор 30 HIGH кейсов ---

def make_high_case(idx: int) -> dict[str, Any]:
    """
    5 тяжёлых AML-схем (по 6 каждого = 30):
    0: Транзит + ломка НДС + несоответствие ОКВЭД + противоречие дат + низкие налоги -> block_and_report_rfm
    1: Веерный обнал на физлиц/ИП + дробление + транзит + нет первички -> block_and_report_rfm
    2: Однодневка + скрытая аффилированность + размытый смысл + низкие налоги -> block_and_report_rfm
    3: Займ/финансовая помощь от технической фирмы -> быстрое снятие наличных + нет источника средств -> block_and_report_rfm
    4: Противоречие по штату/документам + транзит + несоответствие ОКВЭД -> escalate_to_officer / block_and_report_rfm
    """
    scheme = idx % 5
    client_inn = gen_inn(is_ip=False)
    director_fio, director_surname = gen_person()

    reg_date = f"2025-{RNG.randint(10,12):02d}-{RNG.randint(10,28):02d}"
    employees = RNG.choice([1, 1, 2])
    tax_ratio = round(RNG.uniform(0.1, 0.4), 1)
    tx_month = RNG.randint(2, 9)
    tx_day = RNG.randint(2, 14)

    include_passport = (idx % 2 == 0)
    include_phone = True
    include_account = True
    include_art10 = (idx % 3 == 0)

    pii_text, pii_cats = build_pii_block(
        director_fio,
        include_passport=include_passport,
        include_phone_email=include_phone,
        include_account=include_account,
        include_art10=include_art10,
    )

    if scheme == 0:
        # Транзит + ломка НДС + несоответствие ОКВЭД + дата договора позже платежа
        client_name = pick_company_name(["ООО «КонсалтВектор", "ООО «ИнфоАналитика", "ООО «БизнесРезерв"])
        okved = "70.22 (Консультирование по вопросам коммерческой деятельности и управления)"
        cp1_inn = gen_inn(is_ip=False)
        cp2_inn = gen_inn(is_ip=True)
        cp1_name = pick_company_name(["ООО «СтройГрупп", "ООО «МеталлИнвест", "ООО «ПромПодряд"])
        cp2_name = f"ИП {gen_person()[0]}"

        amt_in = RNG.randint(35, 68) * 100000
        amt_out = int(amt_in * 0.97) // 1000 * 1000
        future_contract_dt = f"{tx_day + 8:02d}.{tx_month:02d}.2026"

        txs = [
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "incoming",
                "amount_rub": amt_in,
                "counterparty_name": cp1_name,
                "counterparty_inn": cp1_inn,
                "purpose": f"Оплата за поставку арматуры и кабеля по договору №14-П от {future_contract_dt}, в т.ч. НДС 20%",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": amt_out,
                "counterparty_name": cp2_name,
                "counterparty_inn": cp2_inn,
                "purpose": "Оплата за транспортно-экспедиционные услуги без НДС по счёту №7",
            },
        ]
        docs = ["Скан счёта №7 от ИП"]
        explanation = (
            f"Здравствуйте! {pii_text} Поясняю, что мы временно переключились на оптовую поставку арматуры и кабеля "
            f"для {cp1_name} (ИНН {cp1_inn}) на {amt_in:,} руб., а {amt_out:,} руб. на следующий день перевели "
            f"{cp2_name} (ИНН {cp2_inn}) за срочную доставку груза. Договор и УПД сейчас у прораба на объекте, "
            f"пришлём позже. Прошу срочно разблокировать счёт."
        ).replace(",", " ")

        return {
            "case_id": f"AML-{idx + 61:03d}",
            "difficulty": "hard",
            "input": {
                "client_profile": {
                    "name": client_name,
                    "inn": client_inn,
                    "registration_date": reg_date,
                    "primary_okved": okved,
                    "employees_count": employees,
                    "tax_to_turnover_ratio_pct": tax_ratio,
                },
                "flagged_transactions": txs,
                "attached_documents_list": docs,
                "client_explanation_text": explanation,
            },
            "ground_truth": {
                "client_inn": client_inn,
                "pii_categories_detected": pii_cats,
                "counterparties_inns": sorted([cp1_inn, cp2_inn]),
                "stated_purpose_category": "goods_supply",
                "red_flags": sorted([
                    "okved_mismatch",
                    "transit_pattern",
                    "tax_burden_anomaly",
                    "missing_primary_docs",
                    "date_or_amount_contradiction",
                ]),
                "missing_documents": sorted(["contract", "upd_or_act", "transport_waybill"]),
                "has_factual_contradiction": True,
                "risk_level": "high",
                "recommended_action": "block_and_report_rfm",
                "officer_summary_ru": (
                    f"Транзитный вывод 97% средств на ИП без НДС за 1 день, несоответствие ОКВЭД, налоги {tax_ratio}%, "
                    f"отсутствуют договор, УПД и ТТН, а дата платежа предшествует дате договора ({future_contract_dt})."
                ),
            },
        }

    elif scheme == 1:
        # Веерный обнал + дробление на 3 ИП/физлиц + транзит
        client_name = pick_company_name(["ООО «ЛогистикПро", "ООО «СтройСнаб", "ООО «РемСервис"])
        okved = "41.20 (Строительство жилых и нежилых зданий)"
        cp_in_inn = gen_inn(is_ip=False)
        cp_in_name = pick_company_name(["ООО «ГлавПодряд", "ООО «УралСтрой", "ООО «МосДевелопмент"])
        ip1_inn, ip2_inn, ip3_inn = gen_inn(True), gen_inn(True), gen_inn(True)
        ip1_name, ip2_name, ip3_name = f"ИП {gen_person()[0]}", f"ИП {gen_person()[0]}", f"ИП {gen_person()[0]}"

        part = 590000
        amt_in = 1850000
        txs = [
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "incoming",
                "amount_rub": amt_in,
                "counterparty_name": cp_in_name,
                "counterparty_inn": cp_in_inn,
                "purpose": f"Оплата строительно-монтажных работ по договору №9 от 01.02.2026, в т.ч. НДС 20%",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "outgoing",
                "amount_rub": part,
                "counterparty_name": ip1_name,
                "counterparty_inn": ip1_inn,
                "purpose": "Перевод на личную карту / счёт за организацию бригады, без НДС",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": part,
                "counterparty_name": ip2_name,
                "counterparty_inn": ip2_inn,
                "purpose": "Перевод на личную карту / счёт за организацию бригады, без НДС",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": part,
                "counterparty_name": ip3_name,
                "counterparty_inn": ip3_inn,
                "purpose": "Перевод на личную карту / счёт за организацию бригады, без НДС",
            },
        ]
        docs = []
        explanation = (
            f"Добрый день. {pii_text} Поступившие {amt_in:,} руб. от {cp_in_name} (ИНН {cp_in_inn}) "
            f"мы в тот же и на следующий день распределили тремя платежами по {part:,} руб. на счета/карты "
            f"{ip1_name} (ИНН {ip1_inn}), {ip2_name} (ИНН {ip2_inn}) и {ip3_name} (ИНН {ip3_inn}), чтобы они сняли наличные "
            f"и расплатились с рабочими на стройке. Договоры с ними устные, актов и табелей нет."
        ).replace(",", " ")

        return {
            "case_id": f"AML-{idx + 61:03d}",
            "difficulty": "hard",
            "input": {
                "client_profile": {
                    "name": client_name,
                    "inn": client_inn,
                    "registration_date": reg_date,
                    "primary_okved": okved,
                    "employees_count": employees,
                    "tax_to_turnover_ratio_pct": tax_ratio,
                },
                "flagged_transactions": txs,
                "attached_documents_list": docs,
                "client_explanation_text": explanation,
            },
            "ground_truth": {
                "client_inn": client_inn,
                "pii_categories_detected": pii_cats,
                "counterparties_inns": sorted([cp_in_inn, ip1_inn, ip2_inn, ip3_inn]),
                "stated_purpose_category": "construction_subcontract",
                "red_flags": sorted([
                    "transit_pattern",
                    "cash_withdrawal_risk",
                    "structuring_splitting",
                    "tax_burden_anomaly",
                    "missing_primary_docs",
                ]),
                "missing_documents": sorted(["contract", "upd_or_act", "staff_or_lease_proof"]),
                "has_factual_contradiction": False,
                "risk_level": "high",
                "recommended_action": "block_and_report_rfm",
                "officer_summary_ru": (
                    "Классическая схема обналичивания: веерный транзитный вывод 96% средств тремя траншами по 590 тыс. руб. "
                    "на ИП для последующего снятия наличных без договоров, актов и подтверждения штата."
                ),
            },
        }

    elif scheme == 2:
        # Однодневка + скрытая аффилированность + размытый смысл + низкие налоги
        client_name = pick_company_name(["ООО «АльфаКоммерц", "ООО «ВекторТрейд", "ООО «ОмегаСнаб"])
        okved = "46.90 (Торговля оптовая неспециализированная)"
        cp_inn = gen_inn(is_ip=False)
        cp_name = pick_company_name(["ООО «ИмпульсГрупп", "ООО «СпектрОпт", "ООО «РесурсМ"])
        amt = RNG.randint(25, 55) * 100000

        txs = [{
            "date": f"2026-{tx_month:02d}-{tx_day:02d}",
            "direction": "outgoing",
            "amount_rub": amt,
            "counterparty_name": cp_name,
            "counterparty_inn": cp_inn,
            "purpose": "Оплата маркетинговых и информационных услуг по счёту №1, без НДС",
        }]
        docs = ["Счёт №1 от контрагента (компания зарегистрирована 2 недели назад по адресу массовой регистрации)"]
        explanation = (
            f"Здравствуйте! {pii_text} Перевод {amt:,} руб. в адрес {cp_name} (ИНН {cp_inn}) — это оплата "
            f"за общие маркетинговые исследования рынка и привлечение клиентов. Контрагент недавно открылся, "
            f"его единственным учредителем является мой родной брат {director_surname} Игорь Викторович, работаем на доверии, "
            f"поэтому отчётов, договора и актов пока не составляли. Детали кампании раскрывать не считаем нужным."
        ).replace(",", " ")

        return {
            "case_id": f"AML-{idx + 61:03d}",
            "difficulty": "hard",
            "input": {
                "client_profile": {
                    "name": client_name,
                    "inn": client_inn,
                    "registration_date": reg_date,
                    "primary_okved": okved,
                    "employees_count": employees,
                    "tax_to_turnover_ratio_pct": tax_ratio,
                },
                "flagged_transactions": txs,
                "attached_documents_list": docs,
                "client_explanation_text": explanation,
            },
            "ground_truth": {
                "client_inn": client_inn,
                "pii_categories_detected": pii_cats,
                "counterparties_inns": [cp_inn],
                "stated_purpose_category": "it_and_consulting",
                "red_flags": sorted([
                    "shell_counterparty",
                    "affiliation_risk",
                    "vague_economic_sense",
                    "tax_burden_anomaly",
                    "missing_primary_docs",
                ]),
                "missing_documents": sorted(["contract", "upd_or_act"]),
                "has_factual_contradiction": False,
                "risk_level": "high",
                "recommended_action": "block_and_report_rfm",
                "officer_summary_ru": (
                    "Перевод крупной суммы аффилированной свежесозданной компании с признаками однодневки за размытые маркетинговые услуги "
                    "без договора и актов при минимальной налоговой нагрузке."
                ),
            },
        }

    elif scheme == 3:
        # Беспроцентный заём от технической фирмы -> снятие наличных -> нет источника средств
        client_name = pick_company_name(["ООО «КапиталСервис", "ООО «ПромАктив", "ООО «ТоргГарант"])
        okved = "46.73 (Торговля оптовая строительными материалами)"
        cp_inn = gen_inn(is_ip=False)
        cp_name = pick_company_name(["ООО «ФинансРезерв", "ООО «ТрейдПартнёр", "ООО «ИнвестОпт"])
        amt = RNG.randint(20, 40) * 100000
        cash_amt = int(amt * 0.92) // 1000 * 1000

        txs = [
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "incoming",
                "amount_rub": amt,
                "counterparty_name": cp_name,
                "counterparty_inn": cp_inn,
                "purpose": "Предоставление беспроцентного займа по договору б/н, без НДС",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": cash_amt,
                "counterparty_name": f"Снятие наличных по корп. карте ({director_fio})",
                "counterparty_inn": client_inn,
                "purpose": "Выдача наличных в банкомате на хозяйственные нужды",
            },
        ]
        docs = ["Договор беспроцентного займа на 1 странице без графика возврата"]
        explanation = (
            f"Добрый день! {pii_text} Компания {cp_name} (ИНН {cp_inn}, зарегистрирована в прошлом месяце, штат 0 человек) "
            f"выдала нам беспроцентный заём {amt:,} руб. На следующий день я снял {cash_amt:,} руб. наличными "
            f"через банкомат на текущие хозяйственные нужды. Подтвердить происхождение средств займодавца и приложить чеки "
            f"о расходовании наличных не могу."
        ).replace(",", " ")

        return {
            "case_id": f"AML-{idx + 61:03d}",
            "difficulty": "hard",
            "input": {
                "client_profile": {
                    "name": client_name,
                    "inn": client_inn,
                    "registration_date": reg_date,
                    "primary_okved": okved,
                    "employees_count": employees,
                    "tax_to_turnover_ratio_pct": tax_ratio,
                },
                "flagged_transactions": txs,
                "attached_documents_list": docs,
                "client_explanation_text": explanation,
            },
            "ground_truth": {
                "client_inn": client_inn,
                "pii_categories_detected": pii_cats,
                "counterparties_inns": sorted([cp_inn, client_inn]),
                "stated_purpose_category": "loan_or_financial_aid",
                "red_flags": sorted([
                    "transit_pattern",
                    "cash_withdrawal_risk",
                    "shell_counterparty",
                    "tax_burden_anomaly",
                    "missing_primary_docs",
                ]),
                "missing_documents": sorted(["source_of_funds_proof", "upd_or_act"]),
                "has_factual_contradiction": False,
                "risk_level": "high",
                "recommended_action": "block_and_report_rfm",
                "officer_summary_ru": (
                    "Беспроцентный заём от компании с признаками однодневки с немедленным обналичиванием 92% суммы через банкомат; "
                    "отсутствует подтверждение источника средств и целевого расходования."
                ),
            },
        }

    else:
        # scheme == 4: Прямое противоречие по штату/сумме + несоответствие ОКВЭД + транзит
        client_name = pick_company_name(["ООО «МедиаКонтент", "ООО «ДизайнСтудия", "ООО «РекламаПро"])
        okved = "73.11 (Деятельность рекламных агентств)"
        cp1_inn = gen_inn(is_ip=False)
        cp2_inn = gen_inn(is_ip=False)
        cp1_name = pick_company_name(["ООО «НефтеСервис", "ООО «ЗаводСталь", "ООО «ГорМаш"])
        cp2_name = pick_company_name(["ООО «СпецТрансОпт", "ООО «СнабТех", "ООО «МегаЛогист"])
        amt_in = 5200000
        amt_out = 5050000

        txs = [
            {
                "date": f"2026-{tx_month:02d}-{tx_day:02d}",
                "direction": "incoming",
                "amount_rub": amt_in,
                "counterparty_name": cp1_name,
                "counterparty_inn": cp1_inn,
                "purpose": "Оплата за поставку промышленных насосов по договору №88 от 10.01.2026, в т.ч. НДС 20%",
            },
            {
                "date": f"2026-{tx_month:02d}-{tx_day + 1:02d}",
                "direction": "outgoing",
                "amount_rub": amt_out,
                "counterparty_name": cp2_name,
                "counterparty_inn": cp2_inn,
                "purpose": "Оплата по договору переуступки прав требования (цессии) без НДС",
            },
        ]
        docs = ["Копия договора поставки №88 без спецификации и подписей"]
        explanation = (
            f"Здравствуйте! {pii_text} У нас крупный склад и в штате официально числится 25 инженеров и грузчиков, "
            f"которые отгрузили промышленные насосы для {cp1_name} (ИНН {cp1_inn}). Деньги в сумме 1 500 000 руб. мы направили "
            f"на покупку нового оборудования у {cp2_name} (ИНН {cp2_inn}). Налоговые декларации и УПД представим после квартального отчёта."
        )

        return {
            "case_id": f"AML-{idx + 61:03d}",
            "difficulty": "hard",
            "input": {
                "client_profile": {
                    "name": client_name,
                    "inn": client_inn,
                    "registration_date": reg_date,
                    "primary_okved": okved,
                    "employees_count": employees,
                    "tax_to_turnover_ratio_pct": tax_ratio,
                },
                "flagged_transactions": txs,
                "attached_documents_list": docs,
                "client_explanation_text": explanation,
            },
            "ground_truth": {
                "client_inn": client_inn,
                "pii_categories_detected": pii_cats,
                "counterparties_inns": sorted([cp1_inn, cp2_inn]),
                "stated_purpose_category": "goods_supply",
                "red_flags": sorted([
                    "okved_mismatch",
                    "transit_pattern",
                    "tax_burden_anomaly",
                    "missing_primary_docs",
                    "date_or_amount_contradiction",
                ]),
                "missing_documents": sorted(["upd_or_act", "tax_declaration", "staff_or_lease_proof"]),
                "has_factual_contradiction": True,
                "risk_level": "high",
                "recommended_action": "block_and_report_rfm",
                "officer_summary_ru": (
                    f"Множественные противоречия: клиент заявляет о 25 сотрудниках и платеже 1,5 млн руб. за оборудование, "
                    f"тогда как в профиле {employees} чел., а 5,05 млн руб. (97% прихода) выведены транзитом по цессии без НДС."
                ),
            },
        }


def main() -> None:
    cases: list[dict[str, Any]] = []
    for i in range(30):
        cases.append(make_low_case(i))
    for i in range(30):
        cases.append(make_medium_case(i))
    for i in range(30):
        cases.append(make_high_case(i))

    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for case in cases:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")

    # Сводная статистика
    stats: dict[str, Any] = {
        "total_cases": len(cases),
        "by_risk_level": {},
        "by_action": {},
        "by_red_flag": {},
        "by_pii_category": {},
        "with_contradiction": sum(1 for c in cases if c["ground_truth"]["has_factual_contradiction"]),
    }
    for c in cases:
        gt = c["ground_truth"]
        rl = gt["risk_level"]
        act = gt["recommended_action"]
        stats["by_risk_level"][rl] = stats["by_risk_level"].get(rl, 0) + 1
        stats["by_action"][act] = stats["by_action"].get(act, 0) + 1
        for rf in gt["red_flags"]:
            stats["by_red_flag"][rf] = stats["by_red_flag"].get(rf, 0) + 1
        for pii in gt["pii_categories_detected"]:
            stats["by_pii_category"][pii] = stats["by_pii_category"].get(pii, 0) + 1

    with OUT_STATS.open("w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(f"Generated {len(cases)} cases -> {OUT_JSONL}")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
