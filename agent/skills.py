"""Skill dictionary: canonical skill name -> regex aliases.

Used on both the CV and the job description, so a match means the same
skill was named on both sides.
"""
import re

SKILLS = {
    # languages / core
    "Python": [r"python"],
    "SQL": [r"sql", r"mysql", r"postgres(?:ql)?", r"t-sql", r"pl/sql", r"sqlite", r"bigquery", r"snowflake"],
    "R": [r"r programming", r"\bR\b(?= ?[,/)]| and| or| studio)", r"rstudio", r"tidyverse"],
    "Java": [r"java(?!script)"],
    "C/C++": [r"c\+\+", r"\bc\b(?= ?[,/(]| and)"],
    "JavaScript": [r"javascript", r"typescript", r"node\.?js", r"react"],
    "Django": [r"django"],
    # data stack
    "Pandas": [r"pandas"],
    "NumPy": [r"numpy"],
    "Matplotlib/Seaborn": [r"matplotlib", r"seaborn", r"plotly"],
    "Jupyter": [r"jupyter", r"notebooks?"],
    "Excel": [r"excel", r"spreadsheets?", r"google sheets", r"pivot tables?", r"vlookup|xlookup"],
    "Power BI": [r"power ?bi", r"dax"],
    "Tableau": [r"tableau"],
    "Looker": [r"looker", r"data studio"],
    "Statistics": [r"statistic(?:s|al)", r"hypothesis test", r"a/b test", r"regression analysis", r"probability"],
    "Machine Learning": [r"machine learning", r"\bml\b", r"scikit-?learn", r"sklearn", r"predictive model"],
    "Deep Learning": [r"deep learning", r"pytorch", r"tensorflow", r"keras", r"neural network"],
    "NLP": [r"\bnlp\b", r"natural language", r"text analy[sz]", r"text mining", r"sentiment"],
    "LLM / GenAI": [r"\bllms?\b", r"generative ai", r"genai", r"large language model", r"prompt engineering", r"rag\b", r"langchain"],
    "AI Tools": [r"ai tools", r"chatgpt", r"copilot"],
    "Data Cleaning": [r"data cleaning", r"data cleansing", r"data wrangling", r"data preparation", r"data quality"],
    "EDA": [r"exploratory data analysis", r"\beda\b"],
    "Data Visualization": [r"data visuali[sz]ation", r"visuali[sz]ations?", r"charts?"],
    "Dashboards": [r"dashboards?"],
    "Reporting": [r"reporting", r"kpi reports?"],
    "ETL / Pipelines": [r"\betl\b", r"\belt\b", r"data pipelines?", r"airflow", r"dbt\b"],
    "Spark / Big Data": [r"spark", r"hadoop", r"databricks", r"big data"],
    "Cloud": [r"\baws\b", r"azure", r"\bgcp\b", r"google cloud", r"cloud platforms?"],
    "Git": [r"\bgit\b", r"github", r"gitlab", r"version control"],
    "APIs": [r"\bapis?\b", r"rest api"],
    "Web Scraping": [r"web scraping", r"beautifulsoup", r"scrapy", r"selenium"],
    "Streamlit": [r"streamlit"],
    "Android": [r"android"],
    # business
    "Business Analysis": [r"business analy(?:sis|st|tics)", r"requirements gathering", r"stakeholder"],
    "Market Research": [r"market research", r"competitor analysis", r"customer research"],
    "Digital Marketing": [r"digital marketing", r"marketing campaigns?", r"social media", r"seo\b", r"google analytics"],
    "Branding / Content": [r"branding", r"content strategy", r"content creation", r"copywriting"],
    "Survey / Field Data": [r"surveys?", r"data collection", r"field work", r"census"],
    # design / media
    "Photoshop": [r"photoshop"],
    "Illustrator": [r"illustrator"],
    "Figma": [r"figma"],
    "Canva": [r"canva\b"],
    "UI/UX Design": [r"ui/ux", r"\bux\b", r"user experience", r"user interface", r"wireframes?", r"prototyp"],
    "Graphic Design": [r"graphic design", r"visual design", r"typography"],
    "Video Editing": [r"video editing", r"premiere pro", r"after effects", r"final cut", r"davinci", r"capcut"],
    "Motion Graphics": [r"motion graphics", r"animation"],
    # marketing / sales / support
    "SEO": [r"\bseo\b", r"search engine optimi[sz]ation", r"keyword research"],
    "Paid Ads": [r"facebook ads", r"meta ads", r"google ads", r"\bppc\b", r"paid social", r"paid media"],
    "Email Marketing": [r"email marketing", r"mailchimp", r"klaviyo", r"hubspot"],
    "Copywriting / Writing": [r"copywriting", r"content writing", r"blog posts?", r"technical writing", r"proofread"],
    "Sales": [r"\bsales\b", r"lead generation", r"cold call", r"b2b", r"closing deals"],
    "CRM": [r"\bcrm\b", r"salesforce", r"zoho", r"pipedrive"],
    "Customer Support": [r"customer (?:support|service|success)", r"help ?desk", r"zendesk", r"freshdesk", r"live chat"],
    # finance / admin / people
    "Accounting": [r"accounting", r"bookkeeping", r"quickbooks", r"xero", r"tally", r"ledger", r"reconcil"],
    "Finance": [r"financial (?:analysis|model|reporting)", r"budget(?:ing)?", r"forecasting", r"\bifrs\b", r"\bgaap\b"],
    "Project Management": [r"project management", r"\bjira\b", r"asana", r"trello", r"scrum", r"agile", r"\bpmp\b"],
    # not "recruit"/"onboarding" alone: almost every job post mentions its own hiring process
    "HR / Recruiting": [r"recruiter", r"recruiting experience", r"talent acquisition", r"\bhr (?:generalist|management|operations|experience)", r"human resources (?:management|experience|degree)"],
    "Admin / Virtual Assistant": [r"virtual assistant", r"data entry", r"administrative", r"calendar management", r"scheduling"],
    "Teaching / Training": [r"teaching", r"tutor", r"curriculum", r"lesson plans?", r"instructor"],
    "Microsoft Office": [r"microsoft office", r"ms office", r"ms word", r"powerpoint", r"outlook"],
    # software (beyond data)
    "Web Development": [r"\bhtml\b", r"\bcss\b", r"web development", r"wordpress", r"\bphp\b", r"laravel"],
    "Mobile Development": [r"flutter", r"react native", r"kotlin", r"\bswift\b", r"\bios\b"],
    "DevOps": [r"docker", r"kubernetes", r"ci/cd", r"linux", r"terraform"],
    "Testing / QA": [r"\bqa\b", r"quality assurance", r"test automation", r"manual testing", r"cypress", r"playwright"],
    "Communication": [r"communication skills?", r"communicat(?:e|ion)", r"presentation skills?"],
    "Problem Solving": [r"problem[- ]solving", r"analytical thinking", r"critical thinking"],
    "Teamwork": [r"teamwork", r"collaborat(?:e|ion|ive)"],
    "Leadership": [r"leadership", r"team lead"],
    "English": [r"english"],
}

# Skills an employer asks for that are "nice" rather than core: count half.
SOFT = {"Communication", "Problem Solving", "Teamwork", "Leadership", "English", "Reporting",
        "Data Visualization"}

_COMPILED = {name: re.compile("|".join(f"(?:{a})" for a in aliases), re.I)
             for name, aliases in SKILLS.items()}


def find_skills(text: str) -> set[str]:
    text = text or ""
    return {name for name, rx in _COMPILED.items() if rx.search(text)}
