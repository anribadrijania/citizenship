import re
from PyPDF2 import PdfReader
import json
import sys

def read_pdf_text(pdf_path):
    reader = PdfReader(pdf_path)
    pages = []
    for p in reader.pages:
        text = p.extract_text()
        if text:
            pages.append(text)
    return "\n".join(pages)

def normalize_text(t):
    # normalize whitespace but keep newlines to help splitting if present
    t = t.replace('\r', '\n')
    t = re.sub(r'\n{2,}', '\n\n', t)   # keep paragraph breaks
    t = re.sub(r'[ \t]+', ' ', t)
    return t

def split_into_blocks(text):
    # Matches number + dot + optional whitespace + newline(s)
    blocks = re.split(r'(?=\b\d+\.\s[ა-ჰ])', text)
    return [b.strip() for b in blocks if b.strip()]

def normalize_markers(text):
    # Move markers (ა), ბ), etc.) to same line if preceded by newline
    text = re.sub(r'\n([ა-დ][)\.])', r' \1', text)
    # Remove extra newlines within question
    text = re.sub(r'\n+', ' ', text)
    return text


def parse_block(block):
    m = re.match(r'\s*(\d+)\.\s*(.*)', block, flags=re.S)
    if not m:
        return None
    qid = int(m.group(1))
    rest = m.group(2).strip()

    rest = normalize_markers(rest)

    # Use regex to extract answers
    pattern = r'ა[)\.]\s*(.*?)\s*ბ[)\.]\s*(.*?)\s*გ[)\.]\s*(.*?)\s*დ[)\.]\s*(.*?)(?:სწორი პასუხი|$)'
    m2 = re.search(pattern, rest, flags=re.S)
    if not m2:
        return None

    answers = [a.strip().rstrip(' .;') for a in m2.groups()]

    # Extract correct answer
    correct = None
    cor_match = re.search(r'სწორი პასუხი.*?([ა-დ])', rest)
    if cor_match:
        correct = cor_match.group(1).strip()

    if len(answers) == 4 and correct:
        # question text is everything before first answer marker
        first_marker_pos = min(rest.find(mark) for mark in ['ა)', 'ბ)', 'გ)', 'დ)'])
        question_text = rest[:first_marker_pos].strip()
        return {"id": qid, "question": question_text, "answers": answers, "correct": correct}
    return None


def extract_questions_from_pdf(pdf_path):
    raw = read_pdf_text(pdf_path)
    if not raw:
        print("No text extracted from PDF. Check that PdfReader can read this PDF.", file=sys.stderr)
        return []

    text = normalize_text(raw)
    blocks = split_into_blocks(text)

    parsed = []
    failed_blocks = []
    for b in blocks:
        p = parse_block(b)
        if p:
            parsed.append(p)
        else:
            # Collect some context for debugging if parsing fails
            snippet = b[:300].replace("\n", " ")
            failed_blocks.append(snippet)

    return parsed, failed_blocks

if __name__ == "__main__":
    pdf_path = "law.pdf"
    questions, fails = extract_questions_from_pdf(pdf_path)

    print(f"Parsed {len(questions)} questions.")
    if fails:
        print(f"Failed to parse {len(fails)} blocks (showing up to 5):")
        for s in fails[:5]:
            print("----")
            print(s)
    # Save results
    with open("questions.json", "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

    # print first 5 parsed items for quick verification
    print("\nFirst 5 parsed questions preview:")
    for q in questions[:5]:
        print(f"{q['id']}. {q['question']}")
        for i, a in enumerate(q['answers']):
            print(f"  {['ა','ბ','გ','დ'][i]}) {a}")
        print("  correct:", q['correct'])
