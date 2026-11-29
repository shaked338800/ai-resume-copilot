"""Shared skill vocabulary: canonical names, genuine aliases, category members
and related technologies. Used by requirement parsing, evidence search,
scoring and grounding so they all agree on what counts as "the same skill".

Three relationships, deliberately kept apart:
- alias:   the same thing under another name (K8s = Kubernetes, Postgres =
           PostgreSQL). Full credit.
- member:  a specific tool that satisfies a category requirement (GitHub
           Actions satisfies "CI/CD"; Django experience shows Python). Full
           credit, and only in that direction: "CI/CD" doesn't show GitHub
           Actions.
- related: a different technology with transferable experience (Flask vs
           Django, MySQL vs PostgreSQL, GCP vs AWS). Partial credit only.

The vocabulary is intentionally small and curated. Unknown technologies are
still handled: requirement lines without a known term are assessed by the
model (with verified evidence), not ignored.
"""
import re
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class Skill:
    kind: str  # "tech" | "domain" | "credential"
    aliases: tuple[str, ...] = ()
    members: tuple[str, ...] = ()  # canonical names
    related: tuple[str, ...] = ()  # canonical names
    # Aliases that are ordinary English words in lowercase ("go", "r") only
    # match with this exact casing.
    case_sensitive: tuple[str, ...] = ()


def _s(kind="tech", aliases=(), members=(), related=(), case_sensitive=()):
    return Skill(kind, tuple(aliases), tuple(members), tuple(related), tuple(case_sensitive))


SKILLS: dict[str, Skill] = {
    # --- languages
    "python": _s(aliases=["python", "python3"], members=["django", "fastapi", "flask", "pandas", "pytest", "numpy"]),
    "javascript": _s(aliases=["javascript", "js", "ecmascript"], members=["typescript", "react", "angular", "vue", "node.js"]),
    "typescript": _s(aliases=["typescript"], case_sensitive=["TS"], related=["javascript"]),
    "go": _s(aliases=["golang"], case_sensitive=["Go"], related=["rust"]),
    "rust": _s(aliases=["rust"], related=["go"]),
    "java": _s(aliases=["java"], related=["kotlin"]),
    "kotlin": _s(aliases=["kotlin"], related=["java"]),
    "c#": _s(aliases=["c#", ".net"]),
    "c++": _s(aliases=["c++", "cpp"]),
    "sql": _s(aliases=["sql"], members=["postgresql", "mysql", "sqlite", "sql server"]),
    # --- frameworks / libraries
    "django": _s(aliases=["django"], related=["flask", "fastapi"]),
    "fastapi": _s(aliases=["fastapi"], related=["flask", "django"]),
    "flask": _s(aliases=["flask"], related=["django", "fastapi"]),
    "node.js": _s(aliases=["node.js", "nodejs"], case_sensitive=["Node"], members=["express"], related=["deno"]),
    # "express" is an ordinary English word, so the bare name only matches
    # capitalized ("Express"); "express.js"/"expressjs" match in any case.
    "express": _s(aliases=["express.js", "expressjs"], case_sensitive=["Express"], related=["fastapi", "flask"]),
    "deno": _s(aliases=["deno"]),
    "react": _s(aliases=["react", "react.js", "reactjs"], members=["next.js"], related=["vue", "angular", "svelte"]),
    "next.js": _s(aliases=["next.js", "nextjs"], related=["react"]),
    "angular": _s(aliases=["angular", "angularjs"], related=["react", "vue"]),
    "vue": _s(aliases=["vue", "vue.js", "vuejs"], related=["react", "angular"]),
    "svelte": _s(aliases=["svelte"], related=["react", "vue"]),
    "pandas": _s(aliases=["pandas"]),
    "numpy": _s(aliases=["numpy"]),
    # A requirement for "automated testing" is satisfied by any test framework
    # the resume demonstrates; it says nothing about CI/CD (a separate skill).
    "automated testing": _s(
        aliases=["automated testing", "automated tests", "test automation", "unit testing", "unit tests",
                 "integration testing", "integration tests"],
        members=["pytest", "unittest", "jest", "vitest", "mocha", "end-to-end testing"],
    ),
    # Unit-test frameworks don't show end-to-end (browser) testing.
    "end-to-end testing": _s(
        aliases=["end-to-end testing", "end-to-end tests", "e2e testing", "e2e tests"],
        members=["cypress", "playwright", "selenium"],
    ),
    "pytest": _s(aliases=["pytest"], related=["unittest"]),
    "unittest": _s(aliases=["unittest"], related=["pytest"]),
    "jest": _s(aliases=["jest"], related=["vitest", "mocha"]),
    "vitest": _s(aliases=["vitest"]),
    "mocha": _s(aliases=["mocha"]),
    "celery": _s(aliases=["celery"]),
    "pytorch": _s(aliases=["pytorch", "torch"], related=["tensorflow"]),
    "tensorflow": _s(aliases=["tensorflow", "keras"], related=["pytorch"]),
    "scikit-learn": _s(aliases=["scikit-learn", "sklearn"]),
    "machine learning": _s(aliases=["machine learning"], case_sensitive=["ML"], members=["pytorch", "tensorflow", "scikit-learn"]),
    "grpc": _s(aliases=["grpc"], related=["rest api"]),
    "graphql": _s(aliases=["graphql"], related=["rest api"]),
    # FastAPI and Express are HTTP API frameworks: demonstrated work with them
    # is demonstrated API building. General web frameworks (Django, Flask) also
    # render server-side pages, so they don't count on their own.
    "rest api": _s(aliases=["rest api", "rest apis", "restful"], members=["fastapi", "express"], related=["graphql"]),
    # --- data stores
    "postgresql": _s(aliases=["postgresql", "postgres", "psql"], related=["mysql", "sqlite", "sql server", "mariadb"]),
    "mysql": _s(aliases=["mysql"], related=["postgresql", "mariadb", "sqlite"]),
    "mariadb": _s(aliases=["mariadb"], related=["mysql", "postgresql"]),
    "sqlite": _s(aliases=["sqlite"], related=["postgresql", "mysql"]),
    "sql server": _s(aliases=["sql server", "mssql"], related=["postgresql", "mysql"]),
    "mongodb": _s(aliases=["mongodb", "mongo"], related=["dynamodb"]),
    "dynamodb": _s(aliases=["dynamodb"], related=["mongodb"]),
    "redis": _s(aliases=["redis"]),
    # --- infrastructure
    "docker": _s(aliases=["docker", "dockerized"], related=["podman"]),
    "podman": _s(aliases=["podman"], related=["docker"]),
    "kubernetes": _s(aliases=["kubernetes", "k8s", "eks", "gke", "aks"], related=["docker swarm", "nomad"]),
    "docker swarm": _s(aliases=["docker swarm"]),
    "nomad": _s(aliases=["nomad"]),
    "ecs": _s(aliases=["ecs"]),
    "helm": _s(aliases=["helm"]),
    "terraform": _s(aliases=["terraform"], related=["cloudformation", "pulumi"]),
    "cloudformation": _s(aliases=["cloudformation"], related=["terraform"]),
    "pulumi": _s(aliases=["pulumi"], related=["terraform"]),
    "aws": _s(aliases=["aws", "amazon web services", "ec2", "s3", "lambda", "rds", "iam"], members=["ecs"], related=["gcp", "azure"]),
    "gcp": _s(aliases=["gcp", "google cloud", "cloud run", "bigquery"], related=["aws", "azure"]),
    "azure": _s(aliases=["azure"], related=["aws", "gcp"]),
    "kafka": _s(aliases=["kafka", "apache kafka"], related=["rabbitmq"]),
    "rabbitmq": _s(aliases=["rabbitmq"], related=["kafka"]),
    "message queue": _s(aliases=["message queue", "message queues", "message broker"], members=["kafka", "rabbitmq", "sqs"]),
    "sqs": _s(aliases=["sqs"]),
    "ci/cd": _s(aliases=["ci/cd", "cicd", "continuous integration", "continuous delivery", "continuous deployment"],
                members=["github actions", "gitlab ci", "jenkins", "circleci"]),
    "github actions": _s(aliases=["github actions", "gh actions"], related=["gitlab ci", "jenkins"]),
    "gitlab ci": _s(aliases=["gitlab ci"], related=["github actions", "jenkins"]),
    "jenkins": _s(aliases=["jenkins"], related=["github actions", "gitlab ci"]),
    "circleci": _s(aliases=["circleci"]),
    "airflow": _s(aliases=["airflow", "apache airflow"], related=["dagster", "prefect"]),
    "dagster": _s(aliases=["dagster"]),
    "prefect": _s(aliases=["prefect"]),
    "dbt": _s(aliases=["dbt"]),
    "service mesh": _s(aliases=["service mesh"], members=["istio", "linkerd"]),
    "istio": _s(aliases=["istio"], related=["linkerd"]),
    "linkerd": _s(aliases=["linkerd"], related=["istio"]),
    "prometheus": _s(aliases=["prometheus"]),
    "grafana": _s(aliases=["grafana"]),
    "git": _s(aliases=["git"]),
    "linux": _s(aliases=["linux"]),
    # --- frontend
    "css": _s(aliases=["css", "css3"], members=["sass", "tailwind"]),
    "sass": _s(aliases=["sass", "scss"]),
    "tailwind": _s(aliases=["tailwind", "tailwind css"]),
    "html": _s(aliases=["html", "html5"]),
    "accessibility": _s(aliases=["accessibility", "a11y", "wcag"]),
    "storybook": _s(aliases=["storybook"]),
    "cypress": _s(aliases=["cypress"], related=["playwright", "selenium"]),
    "playwright": _s(aliases=["playwright"], related=["cypress"]),
    "selenium": _s(aliases=["selenium"], related=["cypress"]),
    # --- data / analytics
    "excel": _s(aliases=["excel", "microsoft excel"]),
    "tableau": _s(aliases=["tableau"], related=["power bi", "looker"]),
    "power bi": _s(aliases=["power bi", "powerbi"], related=["tableau", "looker"]),
    "looker": _s(aliases=["looker"], related=["tableau", "power bi"]),
    "statistics": _s(aliases=["statistics", "statistical"], members=["a/b testing", "hypothesis testing"]),
    "a/b testing": _s(aliases=["a/b testing", "a/b tests", "a/b test", "ab testing", "split testing"]),
    "hypothesis testing": _s(aliases=["hypothesis testing"]),
    # --- domains (used to scope experience; e.g. "years of backend development")
    "backend": _s(kind="domain", aliases=["backend", "back-end", "server-side", "api", "apis"]),
    "frontend": _s(kind="domain", aliases=["frontend", "front-end", "user interface"], case_sensitive=["UI"]),
    "data engineering": _s(kind="domain", aliases=["data engineering", "data engineer", "data pipelines", "etl"]),
    "icu": _s(kind="domain", aliases=["icu", "intensive care", "intensive care unit", "critical care"]),
    # --- credentials
    "rn license": _s(kind="credential", aliases=["registered nurse", "rn license"], case_sensitive=["RN"]),
    "bls": _s(kind="credential", aliases=["bls", "basic life support"]),
    "acls": _s(kind="credential", aliases=["acls", "advanced cardiovascular life support"]),
    "ccrn": _s(kind="credential", aliases=["ccrn"]),
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("‑", "-").replace("–", "-")).strip()


def _boundary_pattern(alias: str) -> str:
    # Plural/possessive tolerant, word-bounded; symbols in aliases are literal.
    return rf"(?<![A-Za-z0-9]){re.escape(alias)}(?:s|es|'s)?(?![A-Za-z0-9+#])"


@lru_cache(maxsize=None)
def _alias_index() -> tuple[re.Pattern, re.Pattern | None, dict[str, str], dict[str, str]]:
    insensitive, sensitive = {}, {}
    for canonical, skill in SKILLS.items():
        for alias in skill.aliases:
            insensitive[alias.lower()] = canonical
        for alias in skill.case_sensitive:
            sensitive[alias] = canonical
    ordered = sorted(insensitive, key=len, reverse=True)
    pattern_i = re.compile("|".join(_boundary_pattern(a) for a in ordered), re.IGNORECASE)
    pattern_s = (
        re.compile("|".join(_boundary_pattern(a) for a in sorted(sensitive, key=len, reverse=True)))
        if sensitive
        else None
    )
    return pattern_i, pattern_s, insensitive, sensitive


@dataclass(frozen=True)
class Mention:
    canonical: str
    start: int
    end: int
    text: str


def find_mentions(text: str) -> list[Mention]:
    """Known skills mentioned in text, left to right, without overlaps."""
    text = _norm(text)
    pattern_i, pattern_s, insensitive, sensitive = _alias_index()
    found: list[Mention] = []
    for match in pattern_i.finditer(text):
        raw = match.group(0)
        key = raw.lower()
        canonical = insensitive.get(key) or insensitive.get(re.sub(r"(?:'s|es|s)$", "", key))
        if canonical:
            found.append(Mention(canonical, match.start(), match.end(), raw))
    if pattern_s:
        for match in pattern_s.finditer(text):
            raw = match.group(0)
            if raw not in sensitive:  # plural/possessive; an alias may itself end in "s" ("Express")
                raw = re.sub(r"(?:'s|es|s)$", "", raw)
            if raw in sensitive:
                found.append(Mention(sensitive[raw], match.start(), match.end(), match.group(0)))
    found.sort(key=lambda m: (m.start, -(m.end - m.start)))
    result, last_end = [], -1
    for mention in found:
        if mention.start >= last_end:
            result.append(mention)
            last_end = mention.end
    return result


def canonical(term: str) -> str | None:
    mentions = find_mentions(term)
    if len(mentions) == 1 and mentions[0].end - mentions[0].start >= len(_norm(term)) - 1:
        return mentions[0].canonical
    return None


def kind(canonical_name: str) -> str:
    return SKILLS[canonical_name].kind


def satisfying_skills(canonical_name: str) -> set[str]:
    """Canonical skills whose mention fully satisfies canonical_name: itself and
    its members (two levels, e.g. CI/CD <- GitHub Actions)."""
    result = {canonical_name}
    for member in SKILLS[canonical_name].members:
        result.add(member)
        result.update(SKILLS[member].members)
    return result


# Domain-typical skills that show work in a domain even when the role never
# names it (a "Software Engineer" role building FastAPI services on
# PostgreSQL is backend work). A role qualifies with at least
# DOMAIN_MIN_SKILLS distinct listed skills, at least one of them "core".
# Skills alone don't make a domain: a data analyst using PostgreSQL and
# MySQL has no core backend skill and doesn't qualify.
DOMAIN_EVIDENCE = {
    "backend": {
        "core": {"rest api", "graphql", "grpc", "fastapi", "django", "flask", "express", "node.js"},
        "support": {"postgresql", "mysql", "mariadb", "sqlite", "sql server", "mongodb", "dynamodb", "redis",
                    "kafka", "rabbitmq", "message queue", "sqs", "celery"},
    },
}
DOMAIN_MIN_SKILLS = 2


def domain_evidenced(domain: str, found: set[str]) -> bool:
    """True if the skills found in one role are enough evidence of work in
    `domain` (see DOMAIN_EVIDENCE)."""
    evidence = DOMAIN_EVIDENCE.get(domain)
    if not evidence:
        return False
    core = found & evidence["core"]
    return bool(core) and len(core | (found & evidence["support"])) >= DOMAIN_MIN_SKILLS


def related_skills(canonical_name: str) -> set[str]:
    return set(SKILLS[canonical_name].related) - satisfying_skills(canonical_name)


def relation(required: str, found: str) -> str | None:
    """How a skill found in a resume relates to a required skill."""
    if found in satisfying_skills(required):
        return "exact" if found == required else "member"
    if found in related_skills(required):
        return "related"
    return None


def text_supports(term: str, text: str) -> bool:
    """True if text mentions the term or something that fully satisfies it
    (alias or member). Related technologies don't count. Used by grounding."""
    required = canonical(term)
    if required is None:
        return False
    return any(m.canonical in satisfying_skills(required) for m in find_mentions(text))
