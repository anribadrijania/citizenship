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
    blocks = re.split(r'(?=\b\d+\.\s[ა-ჰ])', text)
    # drop empty leading block
    return [b.strip() for b in blocks if b.strip()]

def parse_block(block):
    """
    Returns (id:int, question_text:str, answers:list_of_4, correct:str) or None if can't parse.
    We'll locate 'ა)', 'ბ)', 'გ)', 'დ)' and 'სწორი პასუხია' by index.
    """
    # get leading number and remainder
    m = re.match(r'\s*(\d+)\.\s*(.*)', block, flags=re.S)
    if not m:
        return None
    qid = int(m.group(1))
    rest = m.group(2).strip()

    # locate option markers
    markers = ['ა)', 'ბ)', 'გ)', 'დ)']
    positions = {}
    for mark in markers:
        idx = rest.find(mark)
        positions[mark] = idx

    # if any marker missing, fail gracefully
    if any(positions[mark] == -1 for mark in markers):
        return None

    # sort markers by position and extract question text as everything before first marker
    first_pos = min(positions[mark] for mark in markers)
    question_text = rest[:first_pos].strip()
    answers = []
    # Extract answer slices between markers in order ა)->ბ), ბ)->გ) ...
    sorted_marks = sorted(markers, key=lambda m: positions[m])
    for i, mark in enumerate(sorted_marks):
        start = positions[mark] + len(mark)
        if i+1 < len(sorted_marks):
            end = positions[sorted_marks[i+1]]
        else:
            # end is either the "სწორი პასუხია" or end of block
            end_tag = rest.find('სწორი პასუხი')
            end = end_tag if end_tag != -1 else len(rest)
        ans_text = rest[start:end].strip().rstrip(' .;')
        answers.append(ans_text)

    # find correct answer text after "სწორი პასუხია:"
    correct = None
    cor_idx = rest.find('სწორი პასუხი')

    if cor_idx != -1:
        # take substring after the marker
        after = rest[cor_idx:]
        # try to extract after pattern like "სწორი პასუხია: ბ) დმანისში;"
        # we'll find the first ')' after the marker and take text after that until semicolon or endline
        # safer: find the first ')' following the marker, then take what's after it.
        paren_idx = after.find(')')
        if paren_idx != -1:
            corr_text = after[paren_idx+1:].strip()
            # cut at semicolon or at period or at end
            for delim in [';', '.', '\n']:
                di = corr_text.find(delim)
                if di != -1:
                    corr_text = corr_text[:di]
            correct = corr_text.strip()
        else:
            # fallback: try to pick last word in the line
            line = after.splitlines()[0]
            parts = line.split(':', 1)
            if len(parts) > 1:
                correct = parts[1].strip().strip(' ;.')
    else:
        # No explicit marker; try to detect trailing "სწ." or similar - skip for now
        correct = None

    # sanity check: must have 4 answers and non-empty correct
    if len(answers) == 4 and correct:
        return {
            "id": qid,
            "question": question_text,
            "answers": answers,
            "correct": correct
        }
    else:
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
    for fail in failed_blocks:
        print(fail[:5])

    return parsed, failed_blocks

if __name__ == "__main__":
    pdf_path = "history.pdf"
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
