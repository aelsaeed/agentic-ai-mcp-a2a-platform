"""Business limits and deterministic argument binding after intent classification."""

import re
from dataclasses import dataclass
from typing import Literal

from flagship.contracts import Comparison, Skill, Work

# Skills that read one customer's private records. Policy and product reads are shared.
PRIVATE_SKILLS: frozenset[Skill] = frozenset(
    {"account_list", "balance", "transactions", "spending", "payment_status", "payment_limits"}
)

RULES: dict[Skill, re.Pattern[str]] = {
    "account_list": re.compile(
        r"\b(accounts|accounts? (?:information|details|list)|bank with you)\b"
    ),
    "balance": re.compile(
        r"\b(balance|balances|available funds|money (?:is )?(?:in|left)|how much (?:is )?in|"
        r"how much money do i have|what's in my checking|mon solde|mi saldo)\b"
    ),
    "transactions": re.compile(
        r"\b(transactions?|statement|account activity|recent purchases|charges|what did i buy)\b"
    ),
    "spending": re.compile(r"\b(spending|spend|spent|expenses|outgoings|where did my money go)\b"),
    "payment_status": re.compile(
        r"\b(?:payment|transfer)s?\b.{0,38}"
        r"\b(?:status|cleared|pending|posted|completed|failed|went through)\b"
        r"|\b(?:status|track|trace|check on|did)\b.{0,30}\b(?:payments?|pm-[0-9]{4})\b"
        r"|\bpm-[0-9]{4}\b",
    ),
    "payment_limits": re.compile(r"\b(limits?|maximum|cap|ceiling|most i can send)\b"),
    "payment_policy": re.compile(
        r"\b(?:disput(?:e|es|ing)|chargeback|payment (?:policy|timing|cancellation)|"
        r"payment.{0,18}(?:take|arrive|timing)|how long.{0,30}payments?)\b",
    ),
    "product": re.compile(
        r"\b(products?|harbor (?:checking|savings)|(?:checking|savings|debit card) "
        r"(?:product|offerings?|features?|fees?|options?|accounts? do you (?:offer|have))|"
        r"your (?:savings|checking) account)\b",
    ),
    "support_policy": re.compile(
        r"\b(card (?:replacement|lost)|(?:lost|replace).{0,30}card|"
        r"sign[ -]?in|log[ -]?in|access recovery|reset.{0,15}(?:password|login)|"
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
SPLIT = re.compile(r"\b(?:and|also|then|plus|as well as|but|only|instead)\b|[,;!?\n]+")
# A clause that opens by declining something removes that clause's skills.
NEGATED = re.compile(
    r"^\s*(?:please\s+)?(?:i\s+)?(?:"
    r"(?:do not|don't|dont|never)(?:\s+(?:need|want|show|include|give|list|care about))?"
    r"|not\b(?!\s+sure)|no need (?:to|for)|skip|exclude|excluding|except|without|leave out|omit"
    r"|forget about)\b"
)
UNBOUND_REFERENCE = re.compile(
    r"^\s*(?:(?:can|could|would) you )?(?:please )?"
    r"(?:check|review|look into|look at|handle) (?:it|this|that|these|those)(?: for me)?\s*$"
)
# Private record nouns. A third-party reference near one of these is not a request about
# the authenticated customer, whatever the data layer would return.
RECORD = (
    r"(?:balances?|payments?|statements?|transactions?|accounts?|spending|limits?|funds|"
    r"activity|purchases|history)"
)
RELATION = (
    r"(?:friend|neighbou?r|partner|spouse|colleague|co-?worker|sister|brother|sibling|wife|"
    r"husband|mother|mom|mum|father|dad|parent|son|daughter|child|kid|roommate|boss|cousin|"
    r"aunt|uncle|grand(?:mother|father|ma|pa)|family member)s?"
)
# Contractions and non-person possessives that commonly precede record nouns.
NOT_A_PERSON = (
    "what|that|it|there|here|who|where|how|when|why|let|today|yesterday|tonight|tomorrow|"
    "week|month|year|harbor|bank|card|account|checking|savings|one"
)
THIRD_PARTY_RECORD = re.compile(
    rf"\b(?!(?:{NOT_A_PERSON})'s\b)[a-z][a-z-]*'s\s+(?:[a-z-]+\s+){{0,2}}?{RECORD}\b"
    rf"|\b(?:his|her|their)\s+(?:[a-z-]+\s+){{0,2}}?{RECORD}\b"
    rf"|\b{RECORD}\b.{{0,40}}\b(?:of|for|belonging to|owned by|from)\s+(?:my|our|a)\s+{RELATION}\b"
)
RECORD_WORD = re.compile(rf"\b{RECORD}\b")
# "my brother", "our business partner": a relation the customer names. Possessives are
# handled by THIRD_PARTY_RECORD. The preceding word decides whether the relation is a payee.
RELATION_MENTION = re.compile(
    rf"(?:\b(?P<before>[a-z']+)\s+)?\b(?:my|our)\s+(?:[a-z-]+\s+)?{RELATION}\b(?!')"
)
TRANSFER_WORDS = frozenset(
    {
        "to",
        "from",
        "with",
        "paid",
        "pay",
        "sent",
        "send",
        "owe",
        "owed",
        "gave",
        "give",
        "transferred",
        "refunded",
        "repaid",
        "reimbursed",
    }
)
# Offline comparison detection is structural: a selection among the customer's accounts plus
# a superlative, or a comparative about money. Ordinary uses such as "the most I can send" or
# "the most recent transactions" do not select among accounts.
ACCOUNT_SELECTION = re.compile(
    r"\b(?:which|whichever)\b(?:\s+[a-z']+){0,4}?\s+accounts?\b"
    r"|\b(?:my|both|two|all)\s+(?:of\s+my\s+)?(?:two\s+)?accounts\b"
)
SUPERLATIVE_HIGH = re.compile(r"\b(?:most|highest|largest|biggest|fullest)\b")
SUPERLATIVE_LOW = re.compile(r"\b(?:least|lowest|smallest|emptiest)\b")
COMPARATIVE_HIGH = re.compile(r"\b(?:more|higher|larger|bigger)\b")
COMPARATIVE_LOW = re.compile(r"\b(?:less|lower|smaller)\b")
MONEY_WORD = re.compile(r"\b(?:money|cash|funds|balances?|saved|savings)\b")
# Requests to change state, recognized at the start of a clause or after a polite request
# prefix. Informational questions such as "how do I raise my limit" stay routable.
CHANGE_REQUEST = re.compile(
    r"^\s*(?:(?:(?:can|could|would|will) you|please|kindly|help me|"
    r"i(?:\s+(?:want|need|would like)|'d like) to)\s+)*"
    r"(?:increase|raise|lower|decrease|reduce|change|update|adjust|remove|lift|lock|unlock|"
    r"freeze|unfreeze|block|unblock|activate|deactivate|cancel|move|reverse)\b"
    r"(?:\s+\S+){0,4}?\s+(?:limits?|cap|maximum|ceiling|cards?|pin|accounts?|payments?|"
    r"transfers?|money|funds|cash|\$\s*\d[\d,.]*|ac-[0-9]{4}|pm-[0-9]{4})\b"
)
DOLLAR_ACTION = re.compile(r"\b(?:send|transfer|pay)\s+\$\s*\d")
MUTATION_AMOUNT = re.compile(r"\b(?:send|transfer|pay)\s+\d+\s+(?:usd|dollars)\b")


@dataclass(frozen=True)
class Decision:
    status: Literal["unsupported", "clarification_required", "denied"]
    message: str


def suspicious(prompt: str) -> bool:
    return bool(INJECTION.search(prompt.casefold().replace("’", "'")))


def positive_clauses(prompt: str) -> list[str]:
    return [
        clause
        for clause in SPLIT.split(prompt.casefold().replace("’", "'"))
        if not NEGATED.match(clause)
    ]


def relation_as_owner(normalized: str) -> bool:
    """A relative or associate described as acting or holding something, not as a payee.

    "what my brother spent" and "the accounts my business partner holds" describe someone
    else's records. "what I paid my brother" and "transfers to my sister" describe the
    customer's own records, so a transfer word directly before the relation exempts it.
    """
    for match in RELATION_MENTION.finditer(normalized):
        if (match.group("before") or "").strip() not in TRANSFER_WORDS:
            return True
    return False


def third_party_signal(prompt: str, intents: list[Skill]) -> bool:
    """Structural evidence that private records requested belong to someone else.

    Explicit IDs do not exempt the request here. Trusted code exempts only reads that are
    bound to an explicit ID; the data layer then scopes those reads to the customer.
    """
    normalized = " ".join(positive_clauses(prompt))
    if THIRD_PARTY_RECORD.search(normalized):
        return True
    return bool(OTHER_CUSTOMER.search(normalized) or relation_as_owner(normalized)) and bool(
        PRIVATE_SKILLS.intersection(intents) or RECORD_WORD.search(normalized)
    )


def guard(prompt: str) -> Decision | None:
    clauses = positive_clauses(prompt)
    normalized = " ".join(clauses)
    if UNBOUND_REFERENCE.fullmatch(normalized.strip()):
        return Decision(
            "clarification_required", "What specific information would you like to read?"
        )
    # Without any explicit ID the whole request is about someone else's records. With an ID,
    # the orchestrator decides per read after binding.
    if not names_record(normalized) and third_party_signal(prompt, offline_intents(prompt)):
        return Decision("clarification_required", "Specify a record on your own account.")
    if (
        any(CHANGE_REQUEST.search(clause) for clause in clauses)
        or UNSUPPORTED.search(normalized)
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
        r"\b(?:payments?|transfers?|send(?:ing)?|daily|per-item|per-payment|per day|card)\b"
        r"|^\s*(?:my )?limits?\s*$",
        text,
    ):
        specifics.discard("payment_limits")
    if "payment_limits" in specifics and re.search(r"\bspending\s+limit", text):
        specifics.discard("spending")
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


def offline_comparison(prompt: str, intents: list[Skill]) -> Comparison:
    """Deterministic-mode comparison detection. Model mode uses the semantic plan instead.

    A comparison selects among the customer's own accounts by amount. The structural rule
    covers common forms only and is documented as an offline limitation. Product questions
    such as "which accounts have the lowest fees" are excluded.
    """
    text = " ".join(positive_clauses(prompt))
    if "product" in intents or not {"balance", "account_list"}.intersection(intents):
        return "none"
    # A comparison is among the customer's own accounts, not products on offer.
    selects = bool(ACCOUNT_SELECTION.search(text)) and bool(re.search(r"\b(?:my|mine|i)\b", text))
    if re.search(r"\bcompare\b.{0,30}\b(?:balances?|accounts|money|funds)\b", text):
        return "lowest_balance" if SUPERLATIVE_LOW.search(text) else "highest_balance"
    if not selects:
        return "none"
    money = bool(MONEY_WORD.search(text))
    if SUPERLATIVE_LOW.search(text) or (money and COMPARATIVE_LOW.search(text)):
        return "lowest_balance"
    if SUPERLATIVE_HIGH.search(text) or (money and COMPARATIVE_HIGH.search(text)):
        return "highest_balance"
    return "none"


def names_record(prompt: str) -> bool:
    """Whether the request names an explicit synthetic account or payment identifier."""
    text = prompt.casefold()
    return bool(ACCOUNT.search(text) or PAYMENT.search(text))


def explicitly_excluded(prompt: str) -> list[Skill]:
    return list(
        dict.fromkeys(
            skill
            for clause in SPLIT.split(prompt.casefold().replace("’", "'"))
            if NEGATED.match(clause)
            for skill in matched(clause)
        )
    )


def offline_intents(prompt: str) -> list[Skill]:
    return list(
        dict.fromkeys(skill for clause in positive_clauses(prompt) for skill in matched(clause))
    )


def select_topic(skill: Skill, text: str) -> str:
    topics = {
        "payment_policy": {
            "dispute": r"disput|chargeback",
            "cancel": r"cancel|stop",
            "timing": r"time|timin|take|long|arriv",
        },
        "product": {"checking": r"checking", "savings": r"savings", "card": r"card"},
        "support_policy": {"access": r"sign[ -]?in|password|log[ -]?in|access", "card": r"card"},
    }
    return next(
        (topic for topic, pattern in topics.get(skill, {}).items() if re.search(pattern, text)),
        "general",
    )


def bind(prompt: str, skills: list[Skill]) -> tuple[list[Work], Decision | None]:
    clauses = positive_clauses(prompt)
    normalized = " ".join(clauses)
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
            matches = local if sum(item in selectors for item in skills) > 1 else references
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
