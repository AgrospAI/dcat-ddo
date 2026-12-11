"""Fetch a DDO through the dcat-ddo wrapper and validate the generated
GeoDCAT-AP / HVD JSON-LD with the SHACL validator (see README.md).

Usage:
    python validate-ddo.py <did> [--type geodcat|hvd|geodcat-hvd]
                               [--wrapper http://localhost:8000]
                               [--validator http://localhost:8080]
"""
import argparse
import json
import sys

import requests


def fetch_transformed(wrapper: str, did: str) -> dict:
    url = f"{wrapper.rstrip('/')}/api/aquarius/assets/ddo/{did}"
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.json()


def validate(validator: str, graph: dict, validation_type: str, domain: str = "dcat"):
    url = f"{validator.rstrip('/')}/shacl/{domain}/upload"
    response = requests.post(
        url,
        files={"file": ("ddo.jsonld", json.dumps(graph), "application/ld+json")},
        data={
            "contentType": "fileType",
            "validationType": validation_type,
            "contentSyntaxType": "application/ld+json",
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.text


def report(html: str) -> bool:
    import re

    results = re.findall(r'"result":"([A-Z]+)"', html)
    errors = re.findall(r"(\d+) error\(s\)", html)
    warnings = re.findall(r"(\d+) warning\(s\)", html)
    success = bool(results) and all(r == "SUCCESS" for r in results)
    print(f"  result: {'VALID' if success else 'INVALID'} "
          f"({', '.join(errors[:1])} error(s), {', '.join(warnings[:1])} warning(s))")
    return success


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("did", help="DDO identifier, e.g. did:ope:...")
    parser.add_argument("--type", default="geodcat-hvd",
                        choices=["geodcat", "hvd", "geodcat-hvd"],
                        help="SHACL validation profile (default: geodcat-hvd)")
    parser.add_argument("--wrapper", default="http://localhost:8000",
                        help="dcat-ddo wrapper base URL")
    parser.add_argument("--validator", default="http://localhost:8080",
                        help="SHACL validator base URL")
    parser.add_argument("--save", metavar="FILE",
                        help="Also store the transformed JSON-LD in FILE")
    args = parser.parse_args()

    print(f"Transforming {args.did} via {args.wrapper} ...")
    graph = fetch_transformed(args.wrapper, args.did)
    if args.save:
        with open(args.save, "w", encoding="utf-8") as fh:
            json.dump(graph, fh, indent=2, ensure_ascii=False)
        print(f"  saved: {args.save}")

    print(f"Validating with profile '{args.type}' at {args.validator} ...")
    html = validate(args.validator, graph, args.type)
    ok = report(html)
    if not ok and "messageIsError" in html:
        print("  validator rejected the input; check the SHACL report.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
