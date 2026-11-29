from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from config.paths import DATA_DIR
from core.db import connect_corpus, now_iso, transaction
from core.deps import require_admin, require_user
from database import get_db
import sqlite3
import json
import os
import re

router = APIRouter(prefix="/annotation", tags=["annotation"])

DATA_DIR = str(DATA_DIR)
QUERIES_PATH = os.path.join(DATA_DIR, "queries.json")
QRELS_UNGRADED_PATH = os.path.join(DATA_DIR, "qrels_ungraded.json")


def load_json(path: str):
    if path in (QUERIES_PATH, QRELS_UNGRADED_PATH):
        pool_path = os.path.join(DATA_DIR, 'qrels', 'pooling.json')
        if os.path.exists(pool_path):
            with open(pool_path, encoding='utf-8') as stream:
                pool = json.load(stream)
            if not pool.get('complete'):
                raise HTTPException(status_code=503, detail='Annotation pool is incomplete')
            field = 'query' if path == QUERIES_PATH else 'hadith_ids'
            return {qid: entry[field] for qid, entry in pool['queries'].items()}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def get_rubric(query_id: str):
    with open(os.path.join(DATA_DIR, 'qrels', 'INFO.md'), encoding='utf-8') as stream:
        text = stream.read()
    match = re.search(r'^### ' + re.escape(query_id) + r' —[^\n]*\n(.*?)(?=^### |^## |\Z)', text, re.M | re.S)
    if not match:
        raise HTTPException(status_code=503, detail='Query rubric is missing')
    return dict(re.findall(r'^- \*\*([012]) =\*\* (.+)$', match.group(1), re.M))


def assigned_queries(conn: sqlite3.Connection, annotator_id: int) -> list[dict]:
    """Assigned query ids with their text, for the sign-in and /auth/me responses."""
    rows = conn.execute("SELECT query_id FROM assignments WHERE annotator_id = ?", (annotator_id,)).fetchall()
    if not rows:
        return []
    texts = load_json(QUERIES_PATH)
    return [{"query_id": row["query_id"], "query": texts.get(row["query_id"], "")} for row in rows]


# Blinded view: annotators see the text and the book name only. Grade, reference and chapter
# titles are withheld because they can anchor a relevance judgment.
_BLANK = {"normalized_grade": "", "reference": "", "in_book_reference": "",
          "chapter_title_english": "", "chapter_title_arabic": ""}


def get_hadith_texts(hadith_ids: list[int]) -> dict[int, dict]:
    results = {hid: {"arabic_hadith": "", "english_hadith": "", "book": "", **_BLANK} for hid in hadith_ids}
    if not hadith_ids:
        return results
    conn = connect_corpus()
    try:
        for start in range(0, len(hadith_ids), 500):
            chunk = hadith_ids[start:start + 500]
            marks = ",".join("?" * len(chunk))
            for row in conn.execute(
                f"SELECT id, Arabic_Text, English_Text, Book FROM hadiths WHERE id IN ({marks})", chunk
            ):
                results[row["id"]] = {"arabic_hadith": row["Arabic_Text"] or "",
                                      "english_hadith": row["English_Text"] or "",
                                      "book": row["Book"] or "", **_BLANK}
    finally:
        conn.close()
    return results


def verify_assignment(annotator_id: int, query_id: str, conn) -> bool:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM assignments WHERE annotator_id = ? AND query_id = ?",
        (annotator_id, query_id),
    )
    return cursor.fetchone() is not None


def get_annotator_labels(annotator_id: int, query_id: str, conn) -> dict[str, int]:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT hadith_id, label FROM annotations WHERE annotator_id = ? AND query_id = ?",
        (annotator_id, query_id),
    )
    return {str(row["hadith_id"]): row["label"] for row in cursor.fetchall()}


def get_progress(annotator_id: int, query_id: str, conn) -> int:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT current_index FROM annotation_progress WHERE annotator_id = ? AND query_id = ?",
        (annotator_id, query_id),
    )
    row = cursor.fetchone()
    return row["current_index"] if row else 0


def set_progress(annotator_id: int, query_id: str, index: int, conn):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO annotation_progress (annotator_id, query_id, current_index) VALUES (?, ?, ?) "
        "ON CONFLICT(annotator_id, query_id) DO UPDATE SET current_index = ?",
        (annotator_id, query_id, index, index),
    )


class LabelPayload(BaseModel):
    hadith_id: int
    index: int
    label: int


@router.get("/queries")
def get_queries(annotator: dict = Depends(require_user)):
    conn = get_db()

    cursor = conn.cursor()
    cursor.execute(
        "SELECT query_id FROM assignments WHERE annotator_id = ?",
        (annotator["id"],),
    )
    assigned_ids = [row["query_id"] for row in cursor.fetchall()]

    queries_data = load_json(QUERIES_PATH)
    qrels_ungraded = load_json(QRELS_UNGRADED_PATH)

    queries = []
    for qid in assigned_ids:
        pooled = qrels_ungraded.get(qid, [])
        total = len(pooled)
        labels = get_annotator_labels(annotator["id"], qid, conn)
        graded = len(labels)
        current_index = get_progress(annotator["id"], qid, conn)

        if current_index >= total:
            current_index = total - 1 if total else 0

        queries.append({
            "query_id": qid,
            "query": queries_data.get(qid, ""),
            "total": total,
            "graded": graded,
            "current_index": current_index,
        })

    conn.close()
    return {"queries": queries}


@router.get("/{query_id}/current")
def get_current_state(query_id: str, annotator: dict = Depends(require_user)):
    conn = get_db()

    if not verify_assignment(annotator["id"], query_id, conn):
        conn.close()
        raise HTTPException(status_code=403, detail="You are not assigned to this query")

    queries_data = load_json(QUERIES_PATH)
    if query_id not in queries_data:
        conn.close()
        raise HTTPException(status_code=404, detail="Query not found")

    query_text = queries_data[query_id]
    pooled_ids = load_json(QRELS_UNGRADED_PATH).get(query_id, [])
    labels = get_annotator_labels(annotator["id"], query_id, conn)
    current_index = get_progress(annotator["id"], query_id, conn)

    if current_index >= len(pooled_ids):
        current_index = len(pooled_ids) - 1 if pooled_ids else 0

    conn.close()

    hadith_texts = get_hadith_texts(pooled_ids)
    pooled_hadiths = [
        {"hadith_id": hid, **hadith_texts.get(hid, {"arabic_hadith": "", "english_hadith": ""})}
        for hid in pooled_ids
    ]

    return {
        "query_id": query_id,
        "query": query_text,
        "rubric": get_rubric(query_id),
        "current_index": current_index,
        "total": len(pooled_ids),
        "pooled_hadiths": pooled_hadiths,
        "labels": labels,
    }


@router.post("/{query_id}/label")
def save_label(query_id: str, payload: LabelPayload, annotator: dict = Depends(require_user)):
    conn = get_db()

    if not verify_assignment(annotator["id"], query_id, conn):
        conn.close()
        raise HTTPException(status_code=403, detail="You are not assigned to this query")

    queries_data = load_json(QUERIES_PATH)
    if query_id not in queries_data:
        conn.close()
        raise HTTPException(status_code=404, detail="Query not found")

    qrels_ungraded = load_json(QRELS_UNGRADED_PATH)
    pooled = qrels_ungraded.get(query_id, [])

    if payload.index < 0 or payload.index >= len(pooled) or pooled[payload.index] != payload.hadith_id:
        conn.close()
        raise HTTPException(status_code=400, detail="Hadith/index does not belong to this assigned query")

    if payload.label not in (0, 1, 2):
        conn.close()
        raise HTTPException(status_code=400, detail="Label must be 0, 1, or 2")

    ts = now_iso()
    next_index = min(payload.index + 1, len(pooled) - 1)
    with transaction(conn):
        conn.execute(
            "INSERT INTO annotations (annotator_id, query_id, hadith_id, label, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(annotator_id, query_id, hadith_id) DO UPDATE SET label = ?, updated_at = ?",
            (annotator["id"], query_id, payload.hadith_id, payload.label, ts, ts, payload.label, ts),
        )
        set_progress(annotator["id"], query_id, next_index, conn)
    conn.close()

    # current_index is clamped to the last item; is_last tells the client the pool is finished.
    return {"success": True, "current_index": next_index, "is_last": payload.index + 1 >= len(pooled)}


@router.post("/{query_id}/navigate")
def navigate(query_id: str, index: int, annotator: dict = Depends(require_user)):
    conn = get_db()

    if not verify_assignment(annotator["id"], query_id, conn):
        conn.close()
        raise HTTPException(status_code=403, detail="You are not assigned to this query")

    queries_data = load_json(QUERIES_PATH)
    if query_id not in queries_data:
        conn.close()
        raise HTTPException(status_code=404, detail="Query not found")

    pooled = load_json(QRELS_UNGRADED_PATH).get(query_id, [])
    if index < 0 or index >= len(pooled):
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid index")

    set_progress(annotator["id"], query_id, index, conn)
    conn.commit()
    conn.close()

    return {"success": True, "current_index": index}


@router.get("/stats/agreement")
def get_agreement_stats(annotator: dict = Depends(require_admin)):
    conn = get_db()

    queries_data = load_json(QUERIES_PATH)
    qrels_ungraded = load_json(QRELS_UNGRADED_PATH)

    cursor = conn.cursor()

    per_query = []
    all_kappas = []
    all_spearmans = []

    for qid in queries_data:
        pooled_ids = qrels_ungraded.get(qid, [])
        if not pooled_ids:
            continue

        cursor.execute(
            "SELECT annotator_id FROM assignments WHERE query_id = ?",
            (qid,),
        )
        annotator_ids = [row["annotator_id"] for row in cursor.fetchall()]

        if len(annotator_ids) < 2:
            per_query.append({
                "query_id": qid,
                "query": queries_data[qid],
                "annotators": len(annotator_ids),
                "kappa": None,
                "agreement": None,
            })
            continue

        all_labels = {}
        for aid in annotator_ids:
            cursor.execute(
                "SELECT hadith_id, label FROM annotations WHERE annotator_id = ? AND query_id = ?",
                (aid, qid),
            )
            all_labels[aid] = {row["hadith_id"]: row["label"] for row in cursor.fetchall()}

        common_ids = set(pooled_ids)
        for aid in annotator_ids:
            common_ids = common_ids & set(all_labels[aid].keys())

        common_ids = sorted(common_ids)
        if len(common_ids) < 2:
            per_query.append({
                "query_id": qid,
                "query": queries_data[qid],
                "annotators": len(annotator_ids),
                "common_labeled": len(common_ids),
                "kappa": None,
                "agreement": None,
            })
            continue

        import numpy as np
        label_matrix = np.array([[all_labels[aid][hid] for hid in common_ids] for aid in annotator_ids])

        from itertools import combinations
        from sklearn.metrics import cohen_kappa_score
        from scipy.stats import spearmanr

        pair_kappas = []
        pair_spearmans = []
        for i, j in combinations(range(len(annotator_ids)), 2):
            k = cohen_kappa_score(label_matrix[i], label_matrix[j])
            if k is not None and not np.isnan(k):
                pair_kappas.append(k)
            rho, _ = spearmanr(label_matrix[i], label_matrix[j])
            if rho is not None and not np.isnan(rho):
                pair_spearmans.append(rho)

        avg_kappa = sum(pair_kappas) / len(pair_kappas) if pair_kappas else None
        avg_spearman = sum(pair_spearmans) / len(pair_spearmans) if pair_spearmans else None

        raw_agree = sum(1 for hid in common_ids
                        if len(set(all_labels[aid][hid] for aid in annotator_ids)) == 1) / len(common_ids)

        if avg_kappa is not None:
            all_kappas.append(avg_kappa)
        if avg_spearman is not None:
            all_spearmans.append(avg_spearman)

        per_query.append({
            "query_id": qid,
            "query": queries_data[qid],
            "annotators": len(annotator_ids),
            "common_labeled": len(common_ids),
            "kappa": round(avg_kappa, 4) if avg_kappa is not None else None,
            "spearman": round(avg_spearman, 4) if avg_spearman is not None else None,
            "raw_agreement": round(raw_agree, 4),
        })

    overall = {
        "mean_kappa": round(sum(all_kappas) / len(all_kappas), 4) if all_kappas else None,
        "mean_spearman": round(sum(all_spearmans) / len(all_spearmans), 4) if all_spearmans else None,
        "queries_with_agreement": len(all_kappas),
        "total_queries": len(queries_data),
    }

    conn.close()
    return {"per_query": per_query, "overall": overall}
