"""FastAPI application entry point."""
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer, util

NS = "http://www.w3.org/2005/Atom"
ARXIV_NS = "http://arxiv.org/schemas/atom"
GITHUB_RE = re.compile(r"https?://github\.com/[^\s,\)\]\"'>]+")

app = FastAPI()
model = SentenceTransformer("finetuned_sbert_minilm")


# ── helpers ───────────────────────────────────────────────────────────────────

def _get_text(entry, tag, ns=NS):
    el = entry.find(f"{{{ns}}}{tag}")
    return el.text.strip() if el is not None and el.text else None


def _extract_github_link(*texts):
    for text in texts:
        if text:
            match = GITHUB_RE.search(text)
            if match:
                return match.group(0).rstrip(".")
    return None


def _fetch_papers(query: str, total: int):
    papers = []
    for start in range(0, total, 20):
        batch = min(20, total - start)
        url = (
            f"http://export.arxiv.org/api/query"
            f"?search_query=all:{quote_plus(query)}&start={start}&max_results={batch}"
        )
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
        except requests.exceptions.Timeout:
            raise HTTPException(status_code=504, detail="arxiv API timed out. Try a smaller total or retry.")
        except requests.exceptions.RequestException as e:
            raise HTTPException(status_code=502, detail=f"arxiv API error: {e}")

        root = ET.fromstring(response.text)
        for entry in root.findall(f"{{{NS}}}entry"):
            raw_id = _get_text(entry, "id")
            paper_id = raw_id.split("/abs/")[-1] if raw_id else None

            pdf_link = html_link = None
            for link in entry.findall(f"{{{NS}}}link"):
                link_type = link.get("type", "")
                href = link.get("href")
                if link_type == "application/pdf":
                    pdf_link = href
                elif link_type == "text/html" or link.get("rel") == "alternate":
                    html_link = href

            comment = _get_text(entry, "comment", ns=ARXIV_NS)
            abstract = _get_text(entry, "summary")

            categories = [
                cat.get("term")
                for cat in entry.findall(f"{{{NS}}}category")
                if cat.get("term")
            ]

            papers.append({
                "paper_id": paper_id,
                "title": _get_text(entry, "title"),
                "abstract": abstract,
                "authors": [
                    a.find(f"{{{NS}}}name").text
                    for a in entry.findall(f"{{{NS}}}author")
                    if a.find(f"{{{NS}}}name") is not None
                ] or None,
                "published": _get_text(entry, "published"),
                "updated": _get_text(entry, "updated"),
                "pdf_link": pdf_link,
                "html_link": html_link,
                "categories": categories if categories else None,
                "github_link": _extract_github_link(comment, abstract),
            })
    return papers


# ── route ─────────────────────────────────────────────────────────────────────

class PaperInput(BaseModel):
    title: str
    abstract: str
    total: int = 20


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/papers/similarity")
def get_papers_with_similarity(body: PaperInput):
    papers = _fetch_papers(body.title, body.total)
    user_title_embedding = model.encode(body.title, convert_to_tensor=True)

    for paper in papers:
        if paper["title"]:
            paper_title_embedding = model.encode(paper["title"], convert_to_tensor=True)
            paper["title_similarity"] = round(util.cos_sim(user_title_embedding, paper_title_embedding).item(), 4)
        else:
            paper["title_similarity"] = None

    papers.sort(key=lambda p: p["title_similarity"] or 0, reverse=True)
    return {"query": body.title, "total": len(papers), "papers": papers}
