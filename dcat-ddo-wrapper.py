from logging import log, INFO
import requests
from flask import Flask, jsonify
from pyld import jsonld
import os

app = Flask(__name__)

TARGET_API_BASE = os.getenv("TARGET_API_BASE", "https://aquarius.pontus-x.eu/api/aquarius/assets/ddo/")

JSONLD_TRANSFORM_CONTEXT = {
    "@context": {
        "@version": 1.1,
        "@vocab": "https://pontus-x/vocab/",
        "pontus-x": "https://pontus-x/vocab/",
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "id": "@id",

        "metadata": "@nest",
        "additionalInformation": "@nest",

        "name": "dct:title",
        "author": "dct:creator",
        "description": "dct:description",
        "tags": "dcat:keyword",
        "categories": "dcat:theme",
        "license": "dct:license",
        "version": "dcat:version",
        "credentials": "dct:accessRights",
        "copyrightHolder": "dct:rightsHolder",
        "serviceEndpoint": "dcat:endpointURL",
        "created": {
            "@id": "dct:issued",
            "@type": "xsd:dateTime"
        },
        "updated": {
            "@id": "dct:modified",
            "@type": "xsd:dateTime"
        },
        "type": {
            "@id": "@type",
            "@type": "@id"
        },
        "Dataset": "dcat:Dataset",
        "Compute": "dcat:DataService"
    }
}

JSONLD_CONTEXT_FRAME = {
    "@context": {
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "pontus-x": "https://pontus-x/vocab/"
    },
    "@type": [ "dcat:Dataset", "pontus-x:Algorithm" ]
}

JSONLD_CONTEXT_OUTPUT = {
    "@context": {
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "pontus-x": "https://pontus-x/vocab/",
    }
}

def capitalize_type_values(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'type' and isinstance(v, str):
                obj[k] = v.capitalize()
            else:
                capitalize_type_values(v)
    elif isinstance(obj, list):
        for item in obj:
            capitalize_type_values(item)

def fix_uris(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'id' and isinstance(v, str):
                obj[k] = "urn:" + v
            else:
                fix_uris(v)
    elif isinstance(obj, list):
        for item in obj:
            fix_uris(item)

@app.route('/api/aquarius/assets/ddo/<assed_did>', methods=['GET'])
def proxy(assed_did):
    try:
        log(INFO, f"Transforming DDO for DID: {assed_did}")
        response = requests.get(f"{TARGET_API_BASE}/{assed_did}")
        response.raise_for_status()
        ddo = response.json()
        capitalize_type_values(ddo)
        fix_uris(ddo)
        ddo["@context"] = JSONLD_TRANSFORM_CONTEXT["@context"]
        expanded = jsonld.expand(ddo)
        framed = jsonld.frame(expanded, JSONLD_CONTEXT_FRAME)
        compacted = jsonld.compact(framed, JSONLD_CONTEXT_OUTPUT)
        return jsonify(compacted), 200, {'Content-Type': 'application/ld+json'}
    except requests.exceptions.RequestException as e:
        return jsonify({
            "error": "Request failed",
            "details": str(e)
        }), getattr(e.response, 'status_code', 500)

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=8000)
