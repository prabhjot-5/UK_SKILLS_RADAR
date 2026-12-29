import spacy
from spacy.matcher import PhraseMatcher
from db import init_db

nlp = spacy.blank("en")
SKILLS = [
    "python", "sql", "java", "javascript", "typescript", "c++", "c#", "r",
    "react", "angular", "vue", "node.js", "django", "flask", "fastapi",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
    "git", "ci/cd", "jenkins", "linux",
    "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch",
    "spacy", "nlp", "machine learning", "deep learning", "data analysis",
    "sqlite", "postgresql", "mongodb", "mysql",
    "streamlit", "plotly", "tableau", "power bi", "excel",
    "spark", "pyspark", "databricks", "snowflake", "airflow", "dbt",
    "llm", "mlops", "etl", "statistics",
    "agile", "scrum", "rest api", "graphql"
]

# other ways job adverts write the same skill
ALIASES = {
    "llm": ["llms", "large language model", "large language models"],
    "aws": ["amazon web services"],
    "gcp": ["google cloud"],
    "rest api": ["rest apis", "restful api", "restful apis"],
    "power bi": ["powerbi", "power-bi"],
    "machine learning": ["machine-learning"],
    "deep learning": ["deep-learning"],
    "vue": ["vue.js"],
    "react": ["react.js", "reactjs"],
    "postgresql": ["postgres"],
    "kubernetes": ["k8s"],
}

matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
for skill in SKILLS:
    names = [skill] + ALIASES.get(skill, [])
    matcher.add(skill, [nlp.make_doc(name) for name in names])

def extract_skills(text):
    if not text:
        return []
    # Adzuna cuts descriptions short, so the last word may be half a word
    if text.endswith("…"):
        text = text[:-1].rsplit(" ", 1)[0]
    doc = nlp.make_doc(text)
    return sorted({nlp.vocab.strings[match_id] for match_id, start, end in matcher(doc)})
def process_postings(conn):
    c=conn.cursor()
    c.execute("DELETE FROM posting_skills")
    c.execute("DELETE FROM skills")
    c.execute("SELECT id, description FROM postings")
    postings =c.fetchall()

    skill_count=0
    for posting_id, description in postings:
        found_skills=extract_skills(description)
        for skill in found_skills:
            c.execute("INSERT OR IGNORE INTO skills (name) VALUES (?)", (skill,))
            c.execute("SELECT id FROM skills WHERE name = ?", (skill,))
            skill_id = c.fetchone()[0]
            c.execute("INSERT OR IGNORE INTO posting_skills (posting_id, skill_id) VALUES (?, ?)",
                       (posting_id, skill_id))
            skill_count += 1

    conn.commit()
    return len(postings), skill_count

if __name__ == "__main__":
    conn = init_db()
    total_postings, total_links = process_postings(conn)
    print(f"Processed {total_postings} postings, created {total_links} skill links.")
    conn.close()
            