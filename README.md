# model-backend

A FastAPI service that fetches research papers from arXiv and ranks them by semantic similarity to a user-supplied title using a fine-tuned Sentence-BERT (MiniLM) model.

---

## Features

- Fetches papers from the arXiv API based on a search query
- Computes cosine similarity between the user's paper title and each arXiv paper title
- Returns results sorted by similarity score (highest first)
- Extracts GitHub links from paper abstracts and comments
- Docker-ready and deployable to Render

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API Framework | FastAPI 0.104.1 |
| Server | Uvicorn 0.24.0 |
| Embeddings | Sentence-Transformers 5.3.0 (fine-tuned MiniLM) |
| Model Architecture | BERT (6 layers, 384 hidden size) |
| Similarity Metric | Cosine Similarity |
| Paper Source | arXiv Atom API |
| Containerization | Docker |
| Deployment | Render |

---

## Project Structure

```
model-backend/
├── finetuned_sbert_minilm/     # Fine-tuned SBERT MiniLM model
│   ├── model.safetensors
│   ├── config.json
│   ├── tokenizer.json
│   └── ...
├── src/
│   └── app/
│       └── main.py             # FastAPI app — all routes and logic
├── Dockerfile                  # Container definition
├── render.yaml                 # Render deployment config
├── requirements.txt            # Python dependencies
├── .dockerignore
└── .gitignore
```

---

## API Endpoints

### `GET /health`
Health check for deployment platforms.

**Response:**
```json
{ "status": "ok" }
```

---

### `POST /papers/similarity`
Fetches arXiv papers matching the title and ranks them by title similarity.

**Request Body:**
```json
{
  "title": "Need of AI in Modern Education",
  "abstract": "Your paper abstract here...",
  "total": 20
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `title` | string | Yes | — | Your paper title (used as arXiv query + similarity reference) |
| `abstract` | string | Yes | — | Your paper abstract (reserved for future use) |
| `total` | integer | No | 20 | Number of arXiv papers to fetch |

**Response:**
```json
{
  "query": "Need of AI in Modern Education",
  "total": 5,
  "papers": [
    {
      "paper_id": "2408.00025v3",
      "title": "Need of AI in Modern Education: in the Eyes of Explainable AI (xAI)",
      "abstract": "...",
      "authors": ["Supriya Manna", "Niladri Sett"],
      "published": "2024-07-31T08:11:33Z",
      "updated": "2025-01-02T21:59:22Z",
      "pdf_link": "https://arxiv.org/pdf/2408.00025v3",
      "html_link": "https://arxiv.org/abs/2408.00025v3",
      "categories": ["cs.AI"],
      "github_link": null,
      "title_similarity": 0.9821
    }
  ]
}
```

---

## Diagrams

### Architectural Design

```mermaid
graph TD
    Client["Client\n(Browser / API Consumer)"]

    subgraph Render["Render Cloud"]
        subgraph Docker["Docker Container"]
            Uvicorn["Uvicorn Server"]
            FastAPI["FastAPI Application"]
            SBERT["Fine-tuned SBERT MiniLM\nfinetuned_sbert_minilm/"]
            Uvicorn --> FastAPI
            FastAPI --> SBERT
        end
    end

    subgraph External["External Services"]
        ArXiv["arXiv Atom API\nexport.arxiv.org"]
    end

    Client -->|"POST /papers/similarity"| Uvicorn
    FastAPI -->|"GET search_query"| ArXiv
    ArXiv -->|"Atom XML"| FastAPI
    FastAPI -->|"JSON Response"| Client
```

---

### Class Diagram

```mermaid
classDiagram
    class PaperInput {
        +str title
        +str abstract
        +int total = 20
    }

    class Paper {
        +str paper_id
        +str title
        +str abstract
        +list authors
        +str published
        +str updated
        +str pdf_link
        +str html_link
        +list categories
        +str github_link
        +float title_similarity
    }

    class SentenceTransformerModel {
        +str model_path
        +encode(text) Tensor
        +cos_sim(t1, t2) float
    }

    class Helpers {
        +_get_text(entry, tag, ns) str
        +_extract_github_link(texts) str
        +_fetch_papers(query, total) list
    }

    class FastAPIApp {
        +GET /health()
        +POST /papers/similarity(body PaperInput)
    }

    FastAPIApp --> PaperInput : receives
    FastAPIApp --> Helpers : calls
    FastAPIApp --> SentenceTransformerModel : encodes with
    Helpers --> Paper : produces
    FastAPIApp --> Paper : returns
```

---

### Entity Relationship Diagram

```mermaid
erDiagram
    REQUEST {
        string title
        string abstract
        int total
    }

    PAPER {
        string paper_id PK
        string title
        string abstract
        string published
        string updated
        string pdf_link
        string html_link
        string github_link
        float title_similarity
    }

    AUTHOR {
        string name
    }

    CATEGORY {
        string term
    }

    REQUEST ||--o{ PAPER : "fetches and scores"
    PAPER ||--o{ AUTHOR : "has"
    PAPER ||--o{ CATEGORY : "belongs to"
```

---

### Sequence Diagram

```mermaid
sequenceDiagram
    actor Client
    participant API as FastAPI
    participant Fetch as _fetch_papers()
    participant ArXiv as arXiv API
    participant SBERT as SBERT Model

    Client->>API: POST /papers/similarity\n{title, abstract, total}
    API->>API: Validate PaperInput

    API->>Fetch: _fetch_papers(title, total)
    loop Every batch of 20
        Fetch->>ArXiv: GET /api/query?search_query=all:{title}&max_results={batch}
        ArXiv-->>Fetch: Atom XML
        Fetch->>Fetch: Parse XML\nExtract fields + GitHub link
    end
    Fetch-->>API: papers[]

    API->>SBERT: encode(user title)
    SBERT-->>API: user_embedding

    loop For each paper
        API->>SBERT: encode(paper title)
        SBERT-->>API: paper_embedding
        API->>API: cos_sim → title_similarity
    end

    API->>API: Sort papers by title_similarity DESC
    API-->>Client: JSON {query, total, papers[]}
```

---

## Running Locally

### Without Docker

```bash
pip install -r requirements.txt
uvicorn src.app.main:app --reload
```

### With Docker

```bash
docker build -t model-backend .
docker run -p 8000:8000 model-backend
```

Visit `http://localhost:8000/docs` for the interactive Swagger UI.

---

## Deploying to Render

1. Push this repository to GitHub
2. Go to [render.com](https://render.com) → **New** → **Web Service**
3. Connect your GitHub repository — Render auto-detects `render.yaml`
4. Click **Deploy**

Render will build the Docker image, run the container, and use `GET /health` to confirm the service is live.

---

## Model Details

| Property | Value |
|----------|-------|
| Base model | MiniLM (all-MiniLM-L6-v2) |
| Architecture | BERT, 6 layers, 12 attention heads, 384 hidden size |
| Fine-tuned with | Sentence-Transformers 5.3.0 |
| Similarity function | Cosine similarity |
| Max sequence length | 512 tokens |

The model is loaded once at startup and kept in memory for all requests.
