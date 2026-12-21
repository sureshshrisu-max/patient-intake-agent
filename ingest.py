"""Collect guideline text and cut it into passages for guidelines/passages.json.

Condition summaries come from the MedlinePlus health topic file (public domain,
"Courtesy of MedlinePlus from the National Library of Medicine"). The two dental
pages come from NIDCR. Text is kept word for word so it can be quoted.

    python ingest.py              downloads the newest MedlinePlus file
    python ingest.py topics.zip   uses a copy you already have
"""
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

LISTING = "https://medlineplus.gov/xml.html"
MEDLINE = "MedlinePlus, National Library of Medicine"
NIDCR = "National Institute of Dental and Craniofacial Research (NIDCR)"
TOPICS = {
    "Tuberculosis": "tb", "Measles": "measles", "Heart Attack": "heart-attack", "Angina": "angina",
    "Stroke": "stroke", "Coronary Artery Disease": "coronary", "COPD": "copd", "Asthma": "asthma",
    "Pneumonia": "pneumonia", "Lung Cancer": "lung-cancer", "Diabetes": "diabetes",
    "Diabetes Type 2": "diabetes-type-2", "Sexually Transmitted Infections": "sti",
    "Hepatitis C": "hepatitis-c", "Urinary Tract Infections": "uti", "Pink Eye": "pink-eye",
    "Cough": "cough", "Chest Pain": "chest-pain", "Breathing Problems": "breathing", "Fever": "fever",
    "Rashes": "rashes", "Headache": "headache", "Abdominal Pain": "abdominal-pain",
    "Tooth Disorders": "tooth",
}
PAGES = {
    "oral-cancer": "https://www.nidcr.nih.gov/health-info/oral-cancer",
    "gum-disease": "https://www.nidcr.nih.gov/health-info/gum-disease",
}
SKIP = {"script", "style", "nav", "header", "footer", "aside", "button", "form", "svg", "noscript"}
BLOCKS = {"p", "li", "h1", "h2", "h3", "h4"}
LIMIT = 900


class Blocks(HTMLParser):
    """Collect (tag, text) for headings, paragraphs and list items inside <main>."""

    def __init__(self):
        super().__init__()
        self.main = self.skip = 0
        self.tag, self.text, self.found = None, [], []

    def flush(self):
        text = " ".join("".join(self.text).split())
        if self.tag and text:
            self.found.append((self.tag, text))
        self.tag, self.text = None, []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.main += 1
        elif tag in SKIP:
            self.skip += 1
        elif tag in BLOCKS:
            self.flush()
            self.tag = tag

    def handle_endtag(self, tag):
        if tag == "main":
            self.flush()
            self.main -= 1
        elif tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCKS:
            self.flush()

    def handle_data(self, data):
        if self.tag and self.main and not self.skip:
            self.text.append(data)


def passages(key, url, html, source, title=""):
    parser = Blocks()
    parser.feed(html)
    parser.flush()
    heading, chunk, made = "", [], []

    def close():
        text = "\n".join(chunk)
        if len(text) > 80 and heading not in ("On this page", "References", "Related Publications", "Additional Resources"):
            made.append({"id": f"{key}-{len(made) + 1}", "title": title or key, "heading": heading, "url": url,
                         "source": source, "retrieved": date.today().isoformat(), "text": text})
        chunk.clear()

    for tag, text in parser.found:
        if tag == "h1":
            title = title or text
        elif tag.startswith("h"):
            close()
            heading = text
        else:
            if sum(map(len, chunk)) + len(text) > LIMIT:
                close()
            chunk.append(text)
    close()
    return made


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "patient-intake-demo"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def newest_file():
    names = re.findall(r"mplus_topics_compressed_\d{4}-\d{2}-\d{2}\.zip", fetch(LISTING).decode("utf-8", "replace"))
    if not names:
        raise SystemExit(f"No topic file listed at {LISTING}")
    return fetch(f"https://medlineplus.gov/xml/{max(names)}")


def medline(data):
    """Passages for the listed topics, from the zipped topic file."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ET.fromstring(archive.read(archive.namelist()[0]))
    made, missing = [], dict(TOPICS)
    for topic in root.findall("health-topic"):
        title = topic.get("title")
        if topic.get("language") != "English" or title not in missing:
            continue
        summary = f"<main>{topic.findtext('full-summary', '')}</main>"
        made += passages(missing.pop(title), topic.get("url"), summary, MEDLINE, title)
    if missing:
        print("Topics not found:", ", ".join(missing))
    return made


def main():
    everything = medline(Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else newest_file())
    print(f"MedlinePlus: {len(everything)} passages")
    for key, url in PAGES.items():
        try:
            made = passages(key, url, fetch(url).decode("utf-8", "replace"), NIDCR)
            print(f"{key}: {len(made)} passages")
            everything += made
        except OSError as error:
            print(f"{key}: failed ({error})")
    out = Path(__file__).parent / "guidelines" / "passages.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(everything, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(everything)} passages")


if __name__ == "__main__":
    main()
