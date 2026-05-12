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
    # Split before each occurrence of "<number>." (keeps the number with the block)
    # Using a lookahead that is simple and safe.
    blocks = re.split(r'(?=(?:\b[IVXLCDM]+(?:\.\d+)+\.)\s[ა-ჰ])', text)
    # drop empty leading block
    return [b.strip() for b in blocks if b.strip()]

def parse_block(block):
    """
    Parses hierarchical questions like:
    I.1.1. Question...
    ა) ...
    ბ) ...
    გ) ...
    დ) ...
    I.1.1. - ბ)
    """
    block = block.strip()

    # 1) Extract Roman ID prefix
    m = re.match(r'\s*([IVXLCDM]+(?:\.\d+)+\.)\s*(.*)', block, flags=re.S)
    if not m:
        return None

    qid = m.group(1)     # keep as string, not integer
    rest = m.group(2).strip()

    # 2) Extract answer options
    markers = ['ა)', 'ბ)', 'გ)', 'დ)']
    positions = {m: rest.find(m) for m in markers}

    # Must have all 4 answer markers
    if any(pos == -1 for pos in positions.values()):
        return None

    sorted_marks = sorted(markers, key=lambda m: positions[m])
    first_pos = positions[sorted_marks[0]]

    question_text = rest[:first_pos].strip()

    answers = []
    for i, mark in enumerate(sorted_marks):
        start = positions[mark] + len(mark)
        if i + 1 < len(sorted_marks):
            end = positions[sorted_marks[i+1]]
        else:
            # answers end where trailing "ID - X)" begins
            # Find trailing answer ID like "I.1.1. - ბ)"
            tail_id = re.search(r'[IVXLCDM]+(?:\.\d+)+\s*\.?\s*-\s*([ა-დ])\)', rest)
            end = tail_id.start() if tail_id else len(rest)

        ans = rest[start:end].strip().rstrip(' .;')
        answers.append(ans)

    # 3) Extract correct answer from trailing line
    corr = re.search(r'[IVXLCDM]+(?:\.\d+)+\s*\.?\s*-\s*([ა-დ])\)', rest)
    if not corr:
        return None

    correct_letter = corr.group(1)  # ა, ბ, გ, or დ

    # Map letter -> actual answer text
    letter_map = {'ა': 0, 'ბ': 1, 'გ': 2, 'დ': 3}
    correct = answers[letter_map[correct_letter]]

    return {
        "id": qid,
        "question": question_text,
        "answers": answers,
        "correct": correct
    }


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
    pdf_path = "georgian.pdf"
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
