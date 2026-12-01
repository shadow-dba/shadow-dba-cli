#!/usr/bin/env python3
"""Build a shadow-dba HTML report from the shared template and a sections fragment.

The template (fonts, CSS, logo, scripts) is never read or written by hand: the
caller writes only the <section> blocks to a small fragment file and this script
puts them into the template. Python 3.9+, standard library only.

Usage
  build_report.py root
      Print the reports folder of this workspace (see reports_root below).
      Run from the project root. Everything a skill saves goes under it.

  build_report.py build --sections FRAG --instance SERVER --type TYPE --subject SUBJECT
                        --title TITLE --description TEXT [--date YYYY-MM-DD]
      New report in <root>/<SERVER>/reports/<date>_<type>_<subject>.html; prints its path.
      Pass --dir DIR instead of --instance to write into another folder (a query case folder).

  build_report.py build --sections FRAG --update REPORT.html [--title T] [--description D]
      Rebuild an existing report in place. Name and type stay; title and
      description stay unless given.

  build_report.py extract REPORT.html --to FRAG
      Write the sections of an existing report to FRAG, to edit and rebuild.

The fragment is deleted after a successful build (pass --keep to keep it).
Navigation links come from the fragment: every <section id="x" data-nav="label">.
"""
import argparse
import datetime
import html
import os
import re
import sys

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "template.html")
START = "<!-- report:sections:start -->"
END = "<!-- report:sections:end -->"
SECTION = re.compile(r"<section\b[^>]*>", re.I)
ATTR = r'\b%s\s*=\s*"([^"]*)"'


# The one place that names the reports folder. Workspaces that already have a
# databases/ folder (made before the folder was renamed) keep using it; all
# others use servers/. To rename the folder, change DEFAULT_ROOT here.
DEFAULT_ROOT = "servers"
LEGACY_ROOT = "databases"


def reports_root():
    return LEGACY_ROOT if os.path.isdir(LEGACY_ROOT) else DEFAULT_ROOT


def instance_dir(name):
    return os.path.join(reports_root(), slug(name))


def fail(msg):
    sys.exit("build_report: " + msg)


def slug(text):
    out = re.sub(r"[^A-Za-z0-9.]+", "-", text.strip()).strip("-.")
    if not out:
        fail("empty --type or --subject")
    return out


def nav_links(fragment):
    links = []
    for tag in SECTION.findall(fragment):
        sid = re.search(ATTR % "id", tag)
        label = re.search(ATTR % "data-nav", tag)
        if sid and label:
            links.append('<a href="#%s">%s</a>' % (sid.group(1), label.group(1)))
    return "\n        ".join(links)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def old_value(page, pattern, what):
    m = re.search(pattern, page, re.S)
    if not m:
        fail("%s not found in the existing report; is it a shadow-dba report?" % what)
    return html.unescape(m.group(1))


def build(args):
    fragment = read(args.sections).strip()
    if not SECTION.search(fragment):
        fail("the fragment has no <section> block")
    for needle in ("<html", "<head", "<body", "<style", "<script", "<link", "{{"):
        if needle in fragment.lower():
            fail("the fragment must hold only <section> blocks; found %r" % needle)

    if args.update:
        out = args.update
        page = read(out)
        if START not in page:
            fail("%s was not built by this script" % out)
        title = args.title or old_value(page, r"<title>(.*?)</title>", "title")
        description = args.description or old_value(
            page, r'<meta name="description" content="(.*?)"', "description")
        rtype = old_value(page, r'<span class="nav-tag">(.*?)</span>', "report type")
    else:
        for name in ("type", "subject", "title", "description"):
            if not getattr(args, name):
                fail("--%s is required for a new report" % name)
        if bool(args.dir) == bool(args.instance):
            fail("pass exactly one of --instance or --dir for a new report")
        folder = args.dir or os.path.join(instance_dir(args.instance), "reports")
        date = args.date or datetime.date.today().isoformat()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            fail("--date must be YYYY-MM-DD")
        rtype = slug(args.type).lower().replace("-", " ")
        out = os.path.join(folder, "%s_%s_%s.html" % (date, slug(args.type).lower(), slug(args.subject)))
        title, description = args.title, args.description

    page = read(TEMPLATE)
    values = {
        "{{TITLE}}": html.escape(title, quote=False),
        "{{DESCRIPTION}}": html.escape(description, quote=True),
        "{{REPORT_TYPE}}": html.escape(rtype, quote=False),
        "{{NAV_LINKS}}": nav_links(fragment),
        "{{SECTIONS}}": "%s\n%s\n    %s" % (START, fragment, END),
    }
    for key, value in values.items():
        if key not in page:
            fail("template.html has no %s placeholder" % key)
        page = page.replace(key, value)

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    if not args.keep:
        os.remove(args.sections)
    print(out)


def extract(args):
    page = read(args.report)
    if START not in page or END not in page:
        fail("%s was not built by this script" % args.report)
    fragment = page.split(START, 1)[1].split(END, 1)[0].strip()
    with open(args.to, "w", encoding="utf-8") as f:
        f.write(fragment + "\n")
    print(args.to)


def main():
    ap = argparse.ArgumentParser(description="Build a shadow-dba HTML report.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--sections", required=True)
    b.add_argument("--update")
    b.add_argument("--dir")
    b.add_argument("--instance")
    b.add_argument("--type")
    b.add_argument("--subject")
    b.add_argument("--title")
    b.add_argument("--description")
    b.add_argument("--date")
    b.add_argument("--keep", action="store_true")
    b.set_defaults(func=build)
    e = sub.add_parser("extract")
    e.add_argument("report")
    e.add_argument("--to", required=True)
    e.set_defaults(func=extract)
    r = sub.add_parser("root")
    r.add_argument("--instance")
    r.set_defaults(func=lambda a: print(instance_dir(a.instance) if a.instance else reports_root()))
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
