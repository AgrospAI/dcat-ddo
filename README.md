# Pontus-X Data Spaces Assets DDO Metadata to DCAT transformation (including GeoDCAT-AP and HVD)

The `dcat-ddo` wrapper transforms Pontus-X Decentralized Document Object (DDOs) into JSON-LD representations based on the [DCAT](https://www.w3.org/TR/vocab-dcat-3/) vocabulary, while supporting additional metadata required for [GeoDCAT-AP](https://semiceu.github.io/GeoDCAT-AP/releases/3.0.0/) and the [DCAT-AP High-Value Datasets (HVD) profile](https://semiceu.github.io/DCAT-AP/releases/3.0.0-hvd/).

The transformation can be understood as three complementary layers:

1. **DDO → DCAT core mapping**: native DDO attributes are mapped to standard DCAT and Dublin Core properties.
2. **Additional metadata → GeoDCAT-AP**: geospatial properties that are not native DDO attributes can be provided through `metadata` or `additionalInformation` and are moved into the root of the resulting dataset representation.
3. **Additional metadata → HVD profile**: HVD-specific properties such as `r5r:hvdCategory` and `r5r:applicableLegislation` can be supplied as additional metadata. The wrapper additionally propagates relevant HVD information to associated `dcat:DataService` resources.

Consequently, the wrapper provides a **DCAT representation with GeoDCAT-AP and HVD profile extensions**, rather than being limited to a fixed mapping of the native DDO schema.

## Transformation overview

| Transformation layer | Purpose | Examples |
|---|---|---|
| **DDO version normalization** | Detects the DDO version and flattens newer DDOs into the structure expected by the mapping. DDO v5.x (Aquarius/Ocean v5) is a Verifiable Credential whose content lives under `credentialSubject` and `credentialSubject.metadata`; the wrapper lifts these fields to the root before mapping. Legacy flat DDOs (v4.x) are processed unchanged. | `credentialSubject.id → @id`, `credentialSubject.metadata.name → dct:title`, `credentialSubject.services → dcat:distribution` / services |
| **DDO → DCAT core mapping** | Converts native DDO properties into standard catalogue metadata. | `name → dct:title`, `description → dct:description`, `tags → dcat:keyword`, `categories → dcat:theme`, `license → dct:license`, `created → dct:issued`, `updated → dct:modified` |
| **DDO additional metadata → GeoDCAT-AP** | Provides geospatial concepts that are not represented by native DDO attributes. Values can be supplied through `metadata` or `additionalInformation` and exposed at the dataset root. | `geodcatap:referenceSystem`, `geodcatap:topicCategory`, `geodcatap:resourceType`, `geodcatap:serviceProtocol`, `geodcatap:serviceType` |
| **DDO/additional metadata → HVD profile** | Adds metadata required to classify and describe High-Value Datasets and propagates relevant information to associated services. | `r5r:hvdCategory`, `r5r:applicableLegislation`, `dcat:contactPoint` |
| **Resource/service transformation** | Represents DDO datasets and computational resources using the corresponding DCAT classes and service properties. | `Dataset → dcat:Dataset`, `Compute → dcat:DataService`, `access → dcat:Distribution`, `serviceEndpoint → dcat:endpointURL`, `access service endpoint → dcat:accessURL` |
| **JSON-LD normalization and enrichment** | Normalizes identifiers and dates, creates RDF agents/resources, frames the JSON-LD output and performs service-level enrichment. | `urn:` identifiers, `foaf:Agent`, `rdfs:Resource`, `foaf:page`, HVD propagation |

## Detailed DDO transformation

| Metadata group | DDO source | Target vocabulary / property | Target resource | Transformation |
|---|---|---|---|---|
| **Identifier** | `id` | `@id` | Dataset / resource | DDO identifier is converted to a URN (`urn:<id>`) before JSON-LD processing. |
| **Title** | `name` | `dct:title` | Dataset / resource | Direct mapping of the DDO name to the Dublin Core title property. |
| **Description** | `description` | `dct:description` | Dataset | Direct mapping to the Dublin Core description property. |
| **Keywords** | `tags` | `dcat:keyword` | Dataset | DDO tags are mapped to DCAT keywords. |
| **Theme / category** | `categories` | `dcat:theme` | Dataset | DDO categories are mapped to the DCAT thematic classification property. |
| **License** | `license` | `dct:license` → `dct:LicenseDocument` | Dataset | Represents the dataset licence. DDO v5 stores it as `{"name": url}`; the wrapper exposes it as a `dct:LicenseDocument` resource node. |
| **Version** | `version` | `dcat:version` | Dataset | Represents the dataset version. |
| **Access rights** | `credentials` | `dct:accessRights` | Dataset / resource | DDO access credentials are represented as access-rights metadata. Empty `allow`/`deny` structures are removed during preprocessing. |
| **Rights holder** | `copyrightHolder` | `dct:rightsHolder` | Dataset | Represents ownership or rights-holder information. |
| **Creation date** | `created` | `dct:issued` + `xsd:dateTime` | Dataset | The DDO creation timestamp is mapped to the Dublin Core issued property with explicit `xsd:dateTime` typing. |
| **Modification date** | `updated` | `dct:modified` + `xsd:dateTime` | Dataset | The DDO update timestamp is mapped to the Dublin Core modified property with explicit `xsd:dateTime` typing. |
| **Creator** | `author` | `dct:creator` → `foaf:Agent` | Dataset | A string-valued DDO author is transformed into a `foaf:Agent` with `foaf:name`. |
| **Dataset type** | `type = Dataset` | `@type → dcat:Dataset` | Dataset | A DDO resource of type `Dataset` is represented as a `dcat:Dataset`. |
| **Computational/service type** | `type = Compute` | `@type → dcat:DataService` | Service | A DDO resource of type `Compute` is represented as a `dcat:DataService`. |
| **Distribution type** | `type = Access` (DDO v5 `services[].type = "access"`) | `@type → dcat:Distribution` | Distribution | Access-style services are represented as `dcat:Distribution` nodes linked from the dataset via `dcat:distribution`. |
| **Distribution access URL** | `serviceEndpoint` (access service) | `dcat:accessURL` | `dcat:Distribution` | The access endpoint is converted into an RDF resource with `@id` and `rdfs:Resource`. |
| **Service endpoint** | `serviceEndpoint` | `dcat:endpointURL` | `dcat:DataService` | The endpoint is converted into an RDF resource with `@id` and `rdfs:Resource`. |
| **Service endpoint page** | `serviceEndpoint` | `foaf:page` | `dcat:DataService` | The endpoint is additionally represented as a `foaf:Document`. |
| **Service contact** | `author` | `dcat:contactPoint` + `vcard:Kind` | `dcat:DataService` | Dataset creator information is propagated to associated data services as a service-level contact point. |
| **Nested additional metadata** | `metadata` | `@nest` | Dataset | The metadata object is flattened into the JSON-LD representation so that its properties can be interpreted as RDF properties. |
| **Nested additional information** | `additionalInformation` | `@nest` | Dataset | Additional information is likewise lifted into the resulting JSON-LD structure, allowing properties not present in the native DDO schema to be represented. |
| **Reference system** | `metadata` / `additionalInformation` | `geodcatap:referenceSystem` | Dataset | A geospatial reference system can be explicitly supplied as additional metadata. The wrapper does not infer it from native DDO fields. |
| **Topic category** | `metadata` / `additionalInformation` | `geodcatap:topicCategory` | Dataset | A GeoDCAT-AP topic category can be supplied as additional metadata and exposed at the dataset root. |
| **Geospatial resource type** | `metadata` / `additionalInformation` | `geodcatap:resourceType` | Dataset | The geospatial resource type can be supplied explicitly because it is not a native DDO attribute. |
| **Spatial/geographic metadata** | `metadata` / `additionalInformation` | GeoDCAT-AP / GeoSPARQL properties | Dataset | Additional geospatial properties can be supplied explicitly and incorporated into the resulting DCAT representation. |
| **Service protocol** | `metadata` / `additionalInformation` | `geodcatap:serviceProtocol` | Data service | The protocol used by a geospatial service can be provided through additional metadata. |
| **Service type** | `metadata` / `additionalInformation` | `geodcatap:serviceType` | Data service | The type of geospatial service can be provided through additional metadata. |
| **HVD category** | `metadata` / `additionalInformation` | `r5r:hvdCategory` | Dataset | Identifies the category of the dataset under the High-Value Datasets profile. |
| **Applicable legislation** | `metadata` / `additionalInformation` | `r5r:applicableLegislation` | Dataset | Identifies legislation applicable to the HVD dataset. |
| **HVD service metadata** | Dataset HVD metadata | `r5r:hvdCategory`, `r5r:applicableLegislation` | Data service | The wrapper propagates HVD category and applicable legislation from the dataset to associated `dcat:DataService` resources. |
| **HVD service contact** | `author` | `dcat:contactPoint` / `vcard:Kind` | Data service | Creator information is propagated to the service to provide contact information at service level. |
| **JSON-LD vocabularies** | Wrapper context | DCAT, DCTERMS, FOAF, GeoSPARQL, vCard, R5R, ELI, etc. | Dataset / service | The JSON-LD context declares the vocabularies required for the DCAT, geospatial and HVD representations. |

## Role of `metadata` and `additionalInformation`

An important feature of the wrapper is that the native DDO schema does not need to contain a dedicated field for every DCAT, GeoDCAT-AP or HVD property.

The JSON-LD context maps both `metadata` and `additionalInformation` using `@nest`. Consequently, properties included in these objects can be lifted into the resulting JSON-LD representation and appear as properties of the dataset rather than remaining encapsulated in a DDO-specific structure.

This mechanism is particularly important for geospatial and HVD metadata. For example, a DDO does not necessarily contain native attributes corresponding to concepts such as:

- `geodcatap:referenceSystem`
- `geodcatap:topicCategory`
- `geodcatap:resourceType`
- `geodcatap:serviceProtocol`
- `geodcatap:serviceType`
- `r5r:hvdCategory`
- `r5r:applicableLegislation`

These properties can nevertheless be provided through the additional metadata associated with the DDO. The wrapper then incorporates them into the resulting JSON-LD dataset representation.

Therefore, the transformation is **extensible rather than limited to a one-to-one mapping of the native DDO schema**.

## HVD-specific service enrichment

The HVD transformation includes an additional post-processing step. When `r5r:hvdCategory` and/or `r5r:applicableLegislation` are present in the transformed dataset, the wrapper propagates these properties to associated `dcat:DataService` and `dcat:Distribution` resources.

The wrapper also propagates creator information as a `dcat:contactPoint` for the service. This ensures that information relevant to the HVD classification of a dataset is also available when the resource is described as a data service.

Conceptually, the resulting structure can be represented as:

```text
DDO
 │
 ├── Native DDO attributes
 │       │
 │       └── DCAT / DCTERMS mappings
 │
 ├── metadata
 │       │
 │       └── additional DCAT / GeoDCAT-AP / HVD properties
 │
 └── additionalInformation
         │
         └── additional DCAT / GeoDCAT-AP / HVD properties
                  │
                  ▼
            JSON-LD Dataset
                  │
          ┌───────┴────────┐
          │                │
     dcat:Dataset     dcat:DataService
          │                │
          └── HVD metadata ┘
              propagation
```

## SHACL validation

The repository includes a Docker-based validation service based on the [European Commission's SHACL Validator](https://github.com/ISAITB/shacl-validator). The validator is configured as a dedicated `dcat` domain and provides three validation profiles:

| Validation type | Profile | SHACL shapes |
|---|---|---|
| `geodcat` | GeoDCAT-AP 3.0 | `shapes/geodcat-ap-SHACL.ttl` |
| `hvd` | DCAT-AP HVD 3.0.0 | `shapes/hvd-SHACL.ttl` |
| `geodcat-hvd` | GeoDCAT-AP + HVD (combined) | Both `shapes/geodcat-ap-SHACL.ttl` and `shapes/hvd-SHACL.ttl` |

The combined `geodcat-hvd` validation type applies both shape sets and is therefore the recommended validation mode when a dataset is intended to conform simultaneously to GeoDCAT-AP and the HVD profile.

### Validator configuration

The validator follows the generic configuration model of the European Commission SHACL Validator. Validation is organised into domains, with each domain containing its configuration and the resources required for validation.

The configuration used by this project is located under:

```text
validator/
└── resources/
    └── dcat/
        ├── config.properties
        ├── shapes/
        │   ├── geodcat-ap-SHACL.ttl
        │   └── hvd-SHACL.ttl
        └── ontologies/
            ├── spdx-ontology.owl.ttl
            ├── media-types.ttl
            └── linguistic-systems.ttl
```

The `dcat` domain is configured in `config.properties`. The relevant configuration associates each validation type with its corresponding SHACL shape graph:

```properties
validator.type = geodcat, hvd, geodcat-hvd

validator.typeLabel.geodcat = GeoDCAT-AP 3.0
validator.typeLabel.hvd = DCAT-AP HVD 3.0.0
validator.typeLabel.geodcat-hvd = GeoDCAT-AP + HVD (combined)

validator.shaclFile.geodcat = shapes/geodcat-ap-SHACL.ttl
validator.shaclFile.hvd = shapes/hvd-SHACL.ttl
validator.shaclFile.geodcat-hvd = shapes/geodcat-ap-SHACL.ttl, shapes/hvd-SHACL.ttl
```

This means that the validation profiles are controlled by the resources under `validator/resources/dcat/`. In particular, the SHACL shape files can be updated independently of the DDO-to-DCAT transformation code.

### Running the validator with Docker Compose

From the repository root, start the validator with:

```bash
docker compose up -d
```

The validator is exposed on port 8080:
`http://localhost:8080`

The configured validation domain is `dcat`, so the web validation interface is:
`http://localhost:8080/shacl/dcat/upload`

The Docker Compose configuration mounts the local validator resources into the container:

```text
./validator/resources
        ↓
/validator/resources
```


and configures the validator resource root as:

```properties
validator.resourceRoot=/validator/resources/
```

As a result, the `dcat` domain and its SHACL resources are loaded directly from the repository's `validator/resources/dcat/` directory.

### Validating a GeoDCAT-AP dataset

1. Start the validator:
   ```bash
   docker compose up -d
   ```
2. Open the validation interface:
   `http://localhost:8080/shacl/dcat/upload`
3. Select **GeoDCAT-AP 3.0** as the validation type.
4. Upload the JSON-LD/RDF representation generated by the `dcat-ddo` wrapper.
5. Run the validation and inspect the generated SHACL validation report.

The validator applies `validator/resources/dcat/shapes/geodcat-ap-SHACL.ttl` to the submitted RDF graph.

### Validating an HVD dataset

To validate the HVD profile:
1. Select **DCAT-AP HVD 3.0.0** as the validation type.
2. The validator applies `validator/resources/dcat/shapes/hvd-SHACL.ttl` to the submitted RDF graph.

This validates the HVD-specific constraints defined for the DCAT-AP HVD profile.

### Validating GeoDCAT-AP and HVD together

For a dataset intended to comply with both GeoDCAT-AP and the HVD profile, select **GeoDCAT-AP + HVD (combined)**.

This validation type is configured as:

```properties
validator.shaclFile.geodcat-hvd = shapes/geodcat-ap-SHACL.ttl, shapes/hvd-SHACL.ttl
```

Both SHACL shape graphs are therefore applied to the same RDF graph:

```text
                    JSON-LD
                       │
                       ▼
              ┌─────────────────┐
              │ SHACL Validator │
              └────────┬────────┘
                       │
             ┌─────────┴─────────┐
             │                   │
             ▼                   ▼
     GeoDCAT-AP shapes       HVD shapes
     geodcat-ap-SHACL.ttl    hvd-SHACL.ttl
             │                   │
             └─────────┬─────────┘
                       ▼
                Validation report
```

This is the recommended option for DDOs containing both geospatial metadata and HVD-specific metadata.

### Stopping the validator

To stop the Docker Compose service:

```bash
docker compose down
```

If the validator configuration or SHACL resources have been modified, restart the service with:

```bash
docker compose down
docker compose up -d
```

### Validating from the command line

The repository includes `validate-ddo.py`, which fetches a DDO through a running
`dcat-ddo` wrapper and submits the generated JSON-LD to the SHACL validator:

```bash
# terminal 1: the wrapper, pointing at the Aquarius/DDO source
TARGET_API_BASE="https://ocean-node.agrospai.udl.cat/api/aquarius/assets/ddo/" \
  python dcat-ddo-wrapper.py

# terminal 2: the validator
docker compose up -d

# terminal 3: transform + validate (default profile: geodcat-hvd)
python validate-ddo.py did:ope:79389e59831dfc30642c21c439d192b8e2f00f8119ce01a2b9d4d7d658676377 \
  --type geodcat-hvd --save ddo-geodcat.jsonld
```

The script exits with status `0` when the SHACL report contains no errors and
`1` otherwise, so it can be used in CI pipelines. `--type` accepts `geodcat`,
`hvd` or `geodcat-hvd`, and `--wrapper` / `--validator` select the service
endpoints (defaults: `http://localhost:8000` and `http://localhost:8080`).

### Validation workflow

The complete transformation and validation workflow is therefore:

```text
                 Pontus-X DDO
                      │
                      ▼
                dcat-ddo wrapper
                      │
          ┌───────────┴───────────┐
          │                       │
   Native DDO fields       metadata /
          │                additionalInformation
          │                       │
          ▼                       ▼
       DCAT/DCTERMS       GeoDCAT-AP / HVD
          │                       │
          └───────────┬───────────┘
                      ▼
                  JSON-LD
                      │
                      ▼
              SHACL Validator
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
      GeoDCAT-AP     HVD     GeoDCAT-AP + HVD

```

The transformation and validation stages are intentionally separated. The `dcat-ddo` wrapper generates the standards-based JSON-LD representation, while the SHACL Validator provides an independent conformance check against the selected application profile.
