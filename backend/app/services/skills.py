"""Skill taxonomy, synonym normalisation, and deterministic extraction from free text."""
import re
from functools import lru_cache

# canonical -> (display, kind, category, [aliases])
_T = {
 "python": ("Python","technical","Software Development",["python3","py"]),
 "javascript": ("JavaScript","technical","Web Development",["js","ecmascript","es6","vanilla js"]),
 "typescript": ("TypeScript","technical","Web Development",["ts"]),
 "java": ("Java","technical","Software Development",["j2ee","spring boot","spring"]),
 "c#": ("C#","technical","Software Development",["csharp","c sharp",".net","dotnet","asp.net"]),
 "c++": ("C++","technical","Software Development",["cpp"]),
 "go": ("Go","technical","Software Development",["golang"]),
 "rust": ("Rust","technical","Software Development",[]),
 "php": ("PHP","technical","Web Development",["laravel","symfony"]),
 "ruby": ("Ruby","technical","Web Development",["ruby on rails","rails"]),
 "swift": ("Swift","technical","Mobile Development",["swiftui"]),
 "kotlin": ("Kotlin","technical","Mobile Development",[]),
 "sql": ("SQL","technical","Data & Analytics",["structured query language","t-sql","pl/sql"]),
 "postgresql": ("PostgreSQL","technical","Data & Analytics",["postgres","psql"]),
 "mysql": ("MySQL","technical","Data & Analytics",["mariadb"]),
 "mongodb": ("MongoDB","technical","Data & Analytics",["mongo"]),
 "redis": ("Redis","technical","Software Development",[]),
 "react": ("React","technical","Web Development",["reactjs","react.js","react native web"]),
 "react native": ("React Native","technical","Mobile Development",[]),
 "vue": ("Vue","technical","Web Development",["vuejs","vue.js","nuxt"]),
 "angular": ("Angular","technical","Web Development",["angularjs"]),
 "next.js": ("Next.js","technical","Web Development",["nextjs","next js"]),
 "node.js": ("Node.js","technical","Web Development",["nodejs","node js","express","expressjs"]),
 "html": ("HTML","technical","Web Development",["html5"]),
 "css": ("CSS","technical","Web Development",["css3","sass","scss"]),
 "tailwind css": ("Tailwind CSS","technical","Web Development",["tailwind"]),
 "django": ("Django","technical","Web Development",[]),
 "flask": ("Flask","technical","Web Development",[]),
 "fastapi": ("FastAPI","technical","Web Development",[]),
 "rest api": ("REST API","technical","Software Development",["restful","rest apis","api development","web api"]),
 "graphql": ("GraphQL","technical","Software Development",[]),
 "flutter": ("Flutter","technical","Mobile Development",["dart"]),
 "android": ("Android","technical","Mobile Development",["android development"]),
 "ios": ("iOS","technical","Mobile Development",["ios development"]),
 "machine learning": ("Machine Learning","technical","Data Science & AI",["ml","scikit-learn","sklearn"]),
 "deep learning": ("Deep Learning","technical","Data Science & AI",["neural networks","pytorch","tensorflow","keras"]),
 "nlp": ("NLP","technical","Data Science & AI",["natural language processing","llm","large language models","langchain","langgraph","transformers"]),
 "computer vision": ("Computer Vision","technical","Data Science & AI",["opencv","image processing"]),
 "data analysis": ("Data Analysis","technical","Data & Analytics",["data analytics","pandas","numpy","data wrangling"]),
 "data visualization": ("Data Visualization","technical","Data & Analytics",["tableau","power bi","powerbi","matplotlib","dashboards"]),
 "excel": ("Excel","technical","Data & Analytics",["microsoft excel","spreadsheets","google sheets"]),
 "web scraping": ("Web Scraping","technical","Data & Analytics",["scrapy","beautifulsoup","crawling","web crawling"]),
 "etl": ("ETL","technical","Data & Analytics",["data pipelines","airflow","data engineering"]),
 "aws": ("AWS","technical","DevOps & Cloud",["amazon web services","ec2","s3","lambda"]),
 "azure": ("Azure","technical","DevOps & Cloud",["microsoft azure"]),
 "gcp": ("GCP","technical","DevOps & Cloud",["google cloud","google cloud platform"]),
 "docker": ("Docker","technical","DevOps & Cloud",["containers","containerization"]),
 "kubernetes": ("Kubernetes","technical","DevOps & Cloud",["k8s"]),
 "ci/cd": ("CI/CD","technical","DevOps & Cloud",["github actions","jenkins","gitlab ci","continuous integration"]),
 "linux": ("Linux","technical","DevOps & Cloud",["bash","shell scripting","unix"]),
 "terraform": ("Terraform","technical","DevOps & Cloud",["infrastructure as code"]),
 "git": ("Git","technical","Software Development",["github","gitlab","version control"]),
 "testing": ("Testing","technical","Software Development",["unit testing","pytest","jest","qa","quality assurance","test automation","selenium"]),
 "cybersecurity": ("Cybersecurity","technical","Security",["security","penetration testing","infosec","owasp"]),
 "blockchain": ("Blockchain","technical","Software Development",["solidity","web3","smart contracts","ethereum"]),
 "wordpress": ("WordPress","technical","Web Development",["woocommerce"]),
 "shopify": ("Shopify","technical","Web Development",[]),
 "figma": ("Figma","technical","Design",["sketch","adobe xd"]),
 "ui/ux design": ("UI/UX Design","technical","Design",["ui design","ux design","user experience","user interface","product design","wireframing","prototyping"]),
 "graphic design": ("Graphic Design","technical","Design",["photoshop","illustrator","adobe creative suite","logo design","branding"]),
 "video editing": ("Video Editing","technical","Design",["premiere pro","after effects","video production"]),
 "seo": ("SEO","non_technical","Marketing",["search engine optimization"]),
 "content writing": ("Content Writing","non_technical","Writing",["copywriting","blogging","article writing","technical writing","content creation"]),
 "social media": ("Social Media","non_technical","Marketing",["social media marketing","community management"]),
 "digital marketing": ("Digital Marketing","non_technical","Marketing",["email marketing","google ads","facebook ads","ppc","growth marketing"]),
 "translation": ("Translation","non_technical","Writing",["localization","proofreading","editing"]),
 "project management": ("Project Management","non_technical","Management",["scrum","agile","kanban","jira","product management","pmp"]),
 "customer support": ("Customer Support","non_technical","Customer Support",["customer service","help desk","technical support"]),
 "sales": ("Sales","non_technical","Sales & Business",["lead generation","business development","crm","salesforce","cold outreach"]),
 "communication": ("Communication","non_technical","General",["public speaking","presentation skills","written communication"]),
 "leadership": ("Leadership","non_technical","Management",["team lead","team management","mentoring"]),
 "accounting": ("Accounting","non_technical","Sales & Business",["bookkeeping","quickbooks","financial analysis","finance"]),
 "virtual assistance": ("Virtual Assistance","non_technical","Customer Support",["administrative support","data entry","virtual assistant"]),
}

CATEGORIES = sorted({v[2] for v in _T.values()} | {"Other"})
_LEVELS = {"entry": 0, "intermediate": 1, "expert": 2}


@lru_cache
def _alias_map() -> dict[str, str]:
    m = {}
    for canon, (disp, _k, _c, aliases) in _T.items():
        for a in [canon, disp.lower(), *aliases]:
            m[a.lower()] = canon
    return m


# Ambiguous words: accepted when a user types them as a skill, but never auto-extracted from prose.
_NOEXTRACT = {"go", "py", "ts", "ml", "qa", "spring", "express", "security", "finance", "editing", "containers", "rails", "mongo", "crm", "dashboards"}


@lru_cache
def _pattern():
    # longest alias first so "react native" beats "react"
    aliases = sorted((a for a in _alias_map() if a not in _NOEXTRACT), key=len, reverse=True)
    parts = []
    for a in aliases:
        esc = re.escape(a)
        parts.append(rf"(?<![A-Za-z0-9+#.]){esc}(?![A-Za-z0-9+#]|\.[A-Za-z0-9])")
    return re.compile("|".join(parts), re.I)


def canonicalize(name: str) -> str:
    n = (name or "").strip().lower()
    return _alias_map().get(n, n)


def display_name(canon: str) -> str:
    return _T[canon][0] if canon in _T else canon.title()


def kind_of(canon: str) -> str:
    return _T[canon][1] if canon in _T else "technical"


def category_of_skill(canon: str) -> str | None:
    return _T[canon][2] if canon in _T else None


def extract_skills(text: str) -> list[str]:
    """Deterministic extraction of canonical skills from free text (also the fallback when no LLM is available)."""
    found, seen = [], set()
    for m in _pattern().finditer(text or ""):
        c = _alias_map()[m.group(0).lower()]
        if c not in seen:
            seen.add(c)
            found.append(c)
    return found


def infer_category(title: str, text: str, skills: list[str], hint: str = "") -> str:
    blob = f"{hint} {title}".lower()
    mapping = [("Mobile Development", ["mobile", "android", "ios", "flutter"]),
               ("Data Science & AI", ["machine learning", "ai engineer", "data scien", "nlp", "llm"]),
               ("Data & Analytics", ["data analyst", "data engineer", "analytics", "bi developer", "database"]),
               ("DevOps & Cloud", ["devops", "sre", "cloud", "infrastructure", "platform engineer"]),
               ("Security", ["security", "pentest"]),
               ("Design", ["design", "ux", "ui ", "illustrat", "video"]),
               ("Web Development", ["frontend", "front-end", "front end", "backend", "back-end", "full stack", "fullstack", "web dev", "wordpress"]),
               ("Marketing", ["marketing", "seo", "growth", "social media"]),
               ("Writing", ["writer", "writing", "content", "editor", "translat"]),
               ("Customer Support", ["support", "customer success", "assistant"]),
               ("Sales & Business", ["sales", "account exec", "business develop", "finance", "account"]),
               ("Management", ["project manager", "product manager", "scrum", "manager"]),
               ("Software Development", ["software", "programmer"])]
    for cat, keys in mapping:
        if any(k in blob for k in keys):
            return cat
    # "Engineer"/"developer" alone is too broad (field engineers, sales engineers, business developers):
    # only call it software work when the job also lists a technical skill.
    if any(k in blob for k in ("engineer", "developer")) and any(kind_of(s) == "technical" for s in skills):
        return "Software Development"
    counts: dict[str, int] = {}
    for s in skills:
        c = category_of_skill(s)
        if c:
            counts[c] = counts.get(c, 0) + 1
    return max(counts, key=counts.get) if counts else "Other"


def extract_experience_level(text: str) -> str | None:
    t = (text or "").lower()
    if re.search(r"\b(senior|sr\.?|lead|principal|staff|expert|architect)\b", t):
        return "expert"
    if re.search(r"\b(junior|jr\.?|entry[- ]level|intern(ship)?|graduate|trainee|beginner)\b", t):
        return "entry"
    if re.search(r"\b(mid[- ]level|intermediate|mid)\b", t):
        return "intermediate"
    m = re.search(r"(\d{1,2})\s*\+?\s*(?:-\s*\d+\s*)?years?", t)
    if m:
        y = int(m.group(1))
        return "entry" if y <= 1 else "intermediate" if y <= 4 else "expert"
    return None


def level_to_int(level: str | None) -> int | None:
    return _LEVELS.get(level) if level else None


def detect_remote(text: str, location: str = "", flag: bool | None = None) -> str:
    if flag is True:
        return "remote"
    blob = f"{location} {text[:600]}".lower()
    if "hybrid" in blob:
        return "hybrid"
    if re.search(r"\bremote|work from home|anywhere|worldwide\b", blob):
        return "remote"
    if flag is False:
        return "onsite"
    return "unknown"
