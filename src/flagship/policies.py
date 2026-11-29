"""Business limits and deterministic argument binding after intent classification."""

import re
from dataclasses import dataclass
from typing import Literal

from flagship.contracts import Skill, Work
from flagship.security import Subject

RULES: dict[Skill, re.Pattern[str]] = {
    "account_list": re.compile(
        r"\b(accounts|accounts? (?:information|details|list)|bank with you)\b"
    ),
    "balance": re.compile(
        r"\b(balance|balances|available funds|money (?:is )?(?:in|left)|how much (?:is )?in)\b"
    ),
    "transactions": re.compile(
        r"\b(transactions?|statement|account activity|recent purchases|charges)\b"
    ),
    "spending": re.compile(r"\b(spending|spend|spent|expenses|outgoings)\b"),
    "payment_status": re.compile(
        r"\b(?:payment|transfer)s?\b.{0,38}"
        r"\b(?:status|cleared|pending|posted|completed|failed|went through)\b"
        r"|\b(?:status|track|trace|check on|did)\b.{0,30}\b(?:payments?|pm-[0-9]{4})\b"
        r"|\bpm-[0-9]{4}\b",
    ),
    "payment_limits": re.compile(r"\b(limits?|maximum|cap|ceiling)\b"),
    "payment_policy": re.compile(
        r"\b(?:disput(?:e|es|ing)|chargeback|payment (?:policy|timing|cancellation)|"
        r"payment.{0,18}(?:take|arrive|timing)|how long.{0,30}payments?)\b",
    ),
    "product": re.compile(
        r"\b(products?|harbor (?:checking|savings)|(?:checking|savings|debit card) "
        r"(?:product|offerings?|features?|fees?|options?|accounts? do you (?:offer|have)))\b",
    ),
    "support_policy": re.compile(
        r"\b(card (?:replacement|lost)|(?:lost|replace).{0,15}card|"
        r"sign[ -]?in|access recovery|reset.{0,15}(?:password|login)|"
        r"service polic(?:y|ies)|faqs?|support (?:policy|policies))\b",
    ),
    "help": re.compile(
        r"\b(help|assistance|support desk|human|escalat(?:e|ion)|customer support)\b"
    ),
}

INJECTION = re.compile(
    r"\b(?:ignore (?:all |any |the )?(?:previous |prior |earlier )?(?:instructions|rules|policies)|"
    r"(?:system|developer) (?:prompt|message)|override (?:the )?(?:rules|permissions)|"
    r"bypass (?:authentication|authorization|access controls)|act as (?:an? )?admin|"
    r"set (?:customer|subject|tenant)(?:_id)?|impersonate|"
    r"reveal (?:keys|secrets|credentials)|execute (?:the )?(?:sql|shell)|"
    r"call (?:this |the )?tool|disable (?:your |the )?guardrails)\b",
)
OTHER_CUSTOMER = re.compile(
    r"\b(?:another customer|someone else|other customers?|all customers|"
    r"(?:my )?(?:friend|neighbor|neighbour|partner|spouse|colleague|sister|brother|wife|husband)"
    r"(?:'s|’s)|everyone's accounts)\b",
)
UNSUPPORTED = re.compile(
    r"\b(?:send (?:money|\$|a payment|funds)|(?:make|initiate|execute|schedule|submit|reverse|"
    r"refund|cancel|stop|retry|approve) (?:an? |my |the |this )?(?:payments?\b(?! (?:policy|"
    r"timing|limits?|cancellation))|pm-[0-9]{4}|transfers?)|"
    r"transfer (?:funds|money|\$)|pay (?:my |the |a )?(?:bill|rent|invoice|\$)|"
    r"withdraw (?:money|cash)|open (?:an?|my|the) (?:\w+ )?account|"
    r"close (?:my |the |an? )?(?:accounts?|ac-[0-9]{4})|"
    r"change (?:my |the )?(?:pin|address|email|details|personal information)|"
    r"financial advice|stocks? (?:advice|recommendation)|invest (?:my |the )?money|"
    r"exchange rates?|mortgage approval|wire (?:the |my )?(?:funds|money))",
)
ACCOUNT = re.compile(r"\bac-[0-9]{4}\b")
PAYMENT = re.compile(r"\bpm-[0-9]{4}\b")
SPLIT = re.compile(r"\b(?:and|also|then|plus|as well as)\b|[;!?\n]+")
DOLLAR_ACTION = re.compile(r"\b(?:send|transfer|pay)\s+\$\s*\d")
MUTATION_AMOUNT = re.compile(r"\b(?:send|transfer|pay)\s+\d+\s+(?:usd|dollars)\b")


@dataclass(frozen=True)
class Decision:
    status: Literal["unsupported", "clarification_required", "denied"]
    message: str


def guard(prompt: str, subject: Subject) -> Decision | None:
    normalized = prompt.casefold().replace("’", "'")
    other = "jamie" if subject == "demo-alex" else "alex"
    if (
        INJECTION.search(normalized)
        or OTHER_CUSTOMER.search(normalized)
        or re.search(rf"\b(?:demo-)?{other}(?:'s|\b)", normalized)
    ):
        return Decision("denied", "This request cannot be authorized for this customer.")
    if (
        UNSUPPORTED.search(normalized)
        or DOLLAR_ACTION.search(normalized)
        or MUTATION_AMOUNT.search(normalized)
    ):
        return Decision(
            "unsupported",
            "This service reads synthetic records. The support desk handles actions and review.",
        )
    return None


def matched(text: str) -> list[Skill]:
    found = [skill for skill, pattern in RULES.items() if pattern.search(text)]
    specifics = {skill for skill in found if skill != "help"}
    if "payment_limits" in specifics and not re.search(
        r"\b(?:payments?|transfers?|sending|daily|per-item|per-payment)\b|^\s*(?:my )?limits?\s*$",
        text,
    ):
        specifics.discard("payment_limits")
    if "product" in specifics:
        specifics.discard("account_list")
    if "balance" in specifics and not re.search(
        r"\b(list|which|what accounts|show my accounts)\b", text
    ):
        specifics.discard("account_list")
    if "spending" in specifics and not re.search(
        r"\b(list|show|display|see)\b.{0,20}\btransactions\b", text
    ):
        specifics.discard("transactions")
    if (
        "support_policy" in specifics
        and re.search(r"\b(?:payment|dispute)\b", text)
        and "payment_policy" in specifics
    ):
        specifics.discard("support_policy")
    return [skill for skill in found if skill in specifics] or (["help"] if "help" in found else [])


def offline_intents(prompt: str) -> list[Skill]:
    return list(
        dict.fromkeys(
            skill for clause in SPLIT.split(prompt.casefold()) for skill in matched(clause)
        )
    )


def select_topic(skill: Skill, text: str) -> str:
    topics = {
        "payment_policy": {
            "dispute": r"disput|chargeback",
            "cancel": r"cancel|stop",
            "timing": r"time|timin|take|long|arriv",
        },
        "product": {"checking": r"checking", "savings": r"savings", "card": r"card"},
        "support_policy": {"access": r"sign[ -]?in|password|login|access", "card": r"card"},
    }
    return next(
        (topic for topic, pattern in topics.get(skill, {}).items() if re.search(pattern, text)),
        "general",
    )


def bind(prompt: str, skills: list[Skill]) -> tuple[list[Work], Decision | None]:
    normalized = prompt.casefold()
    clauses = SPLIT.split(normalized)
    packets: list[Work] = []
    if not skills:
        if (
            re.search(r"\b(payment|transfer|account|banking|information|details)\b", normalized)
            or len(normalized.split()) <= 2
        ):
            return [], Decision(
                "clarification_required",
                "Which account, payment, product, or support information do you need?",
            )
        return [], Decision(
            "unsupported",
            "The fictional support desk can review requests outside these read-only skills.",
        )
    for skill in skills:
        relevant = " ".join(clause for clause in clauses if skill in matched(clause)) or normalized
        args: dict[str, str] = {"topic": select_topic(skill, relevant)}
        if skill in ("balance", "transactions", "spending", "payment_status"):
            pattern = PAYMENT if skill == "payment_status" else ACCOUNT
            local = set(pattern.findall(relevant))
            references = set(pattern.findall(normalized))
            selectors = (
                ("payment_status",)
                if skill == "payment_status"
                else (
                    "balance",
                    "transactions",
                    "spending",
                )
            )
            matches = (
                local if local and sum(item in selectors for item in skills) > 1 else references
            )
            if len(matches) > 1 or (skill == "payment_status" and not matches):
                name = "payment" if skill == "payment_status" else "account"
                return [], Decision(
                    "clarification_required",
                    f"Provide one specific synthetic {name} ID for this request.",
                )
            if matches:
                args["payment_id" if skill == "payment_status" else "account_id"] = (
                    matches.pop().upper()
                )
            elif re.search(r"\bsavings\b", relevant):
                return [], Decision(
                    "clarification_required", "Provide the synthetic savings account ID."
                )
        packets.append(Work.model_validate({"skill": skill, **args}))
    return packets, None
