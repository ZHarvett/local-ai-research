# Attribution and licences (D17)

<!-- sources: configs/bench/sources.toml, data/bench/admission/records.jsonl, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/sets/tierb.json, data/bench/admission/tierb-records.jsonl, data/bench/images/index.json, docs/bench/step2/tierb.md, LICENSE, LICENSE-DATA.md -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

## Datasets

Step 1 used one task source. Its licence and attribution are:

| dataset | used for | licence | attribution |
|---|---|---|---|
| `nebius/SWE-rebench-leaderboard` (Hugging Face; split `test`; the same 860 ids as the Harbor Hub mirror `swe-rebench/swe-rebench-leaderboard` v1.0.1) | the 215-id 2026 subset approved by E-018; all 64 admitted tasks | CC-BY-4.0 | SWE-rebench (Nebius); the dataset card at `https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard` |

SWE-bench-Live's public datasets were inspected under D11 and contributed no candidate
(0 tasks met D11's fresh-Python-with-image rule), so no SWE-bench-Live task or text is used
or redistributed. The task images come from the public `swerebench` registry named by the
dataset; the admitted images are identified by id in `data/bench/admission/records.jsonl` and
`data/bench/images/index.json`.

## Admitted tasks

Every admitted task's repository and the repository licence recorded by its admission record
(R15). Set is dev or milestone; the 43 measured milestone tasks are plan positions 0 to 42.

| task | repository | licence | set |
|---|---|---|---|
| `beever-ai__beever-atlas-102` | `beever-ai/beever-atlas` | Apache-2.0 | dev |
| `conan-io__conan-19735_interface` | `conan-io/conan` | MIT | dev |
| `koxudaxi__datamodel-code-generator-2993` | `koxudaxi/datamodel-code-generator` | MIT | dev |
| `koxudaxi__datamodel-code-generator-3071` | `koxudaxi/datamodel-code-generator` | MIT | dev |
| `line__line-bot-sdk-python-981_interface` | `line/line-bot-sdk-python` | Apache-2.0 | dev |
| `oemof__tespy-921` | `oemof/tespy` | MIT | dev |
| `pandas-dev__pandas-64104` | `pandas-dev/pandas` | BSD-3-Clause | dev |
| `python-wheel-build__fromager-1106` | `python-wheel-build/fromager` | Apache-2.0 | dev |
| `sissbruecker__linkding-1291` | `sissbruecker/linkding` | MIT | dev |
| `sunpy__sunpy-8548_interface` | `sunpy/sunpy` | BSD-2-Clause | dev |
| `agronholm__anyio-1134` | `agronholm/anyio` | MIT | milestone |
| `alibaba__opensandbox-426` | `alibaba/opensandbox` | Apache-2.0 | milestone |
| `alibaba__opensandbox-816` | `alibaba/opensandbox` | Apache-2.0 | milestone |
| `apache__iceberg-python-3295` | `apache/iceberg-python` | Apache-2.0 | milestone |
| `astronomy-commons__lsdb-1349` | `astronomy-commons/lsdb` | BSD-3-Clause | milestone |
| `astropy__astropy-19438` | `astropy/astropy` | BSD-3-Clause | milestone |
| `avaiga__taipy-2797` | `avaiga/taipy` | Apache-2.0 | milestone |
| `aws__bedrock-agentcore-sdk-python-279_interface` | `aws/bedrock-agentcore-sdk-python` | Apache-2.0 | milestone |
| `beeware__briefcase-2651` | `beeware/briefcase` | BSD-3-Clause | milestone |
| `conan-io__conan-19604` | `conan-io/conan` | MIT | milestone |
| `copier-org__copier-2646` | `copier-org/copier` | MIT | milestone |
| `databricks__dbt-databricks-1428` | `databricks/dbt-databricks` | Apache-2.0 | milestone |
| `deepset-ai__haystack-10547` | `deepset-ai/haystack` | Apache-2.0 | milestone |
| `delgan__loguru-1425` | `delgan/loguru` | MIT | milestone |
| `deltares__hydrolib-core-1049_interface` | `deltares/hydrolib-core` | MIT | milestone |
| `idaholab__montepy-882` | `idaholab/montepy` | MIT | milestone |
| `itsdnns__docsight-437` | `itsdnns/docsight` | MIT | milestone |
| `jlowin__fastmcp-3235` | `jlowin/fastmcp` | Apache-2.0 | milestone |
| `jlowin__fastmcp-3237_interface` | `jlowin/fastmcp` | Apache-2.0 | milestone |
| `joke2k__django-environ-592` | `joke2k/django-environ` | MIT | milestone |
| `jsonpickle__jsonpickle-588` | `jsonpickle/jsonpickle` | BSD-3-Clause | milestone |
| `keras-team__keras-22138` | `keras-team/keras` | Apache-2.0 | milestone |
| `koxudaxi__datamodel-code-generator-3046` | `koxudaxi/datamodel-code-generator` | MIT | milestone |
| `marshmallow-code__marshmallow-2925_interface` | `marshmallow-code/marshmallow` | MIT | milestone |
| `meltano__meltano-9950` | `meltano/meltano` | MIT | milestone |
| `nesquena__hermes-webui-1818` | `nesquena/hermes-webui` | MIT | milestone |
| `nesquena__hermes-webui-330_interface` | `nesquena/hermes-webui` | MIT | milestone |
| `newton-physics__newton-1653` | `newton-physics/newton` | Apache-2.0 | milestone |
| `nolar__kopf-1225` | `nolar/kopf` | MIT | milestone |
| `omni-us__jsonargparse-839` | `omni-us/jsonargparse` | MIT | milestone |
| `packit__packit-2684` | `packit/packit` | MIT | milestone |
| `pallets__click-3239` | `pallets/click` | BSD-3-Clause | milestone |
| `pennylaneai__pennylane-9298` | `pennylaneai/pennylane` | Apache-2.0 | milestone |
| `psd-tools__psd-tools-593` | `psd-tools/psd-tools` | MIT | milestone |
| `pyinfra-dev__pyinfra-1665` | `pyinfra-dev/pyinfra` | MIT | milestone |
| `python-markdown__markdown-1587` | `python-markdown/markdown` | BSD-3-Clause | milestone |
| `raullenchai__rapid-mlx-227` | `raullenchai/rapid-mlx` | Apache-2.0 | milestone |
| `raullenchai__rapid-mlx-289` | `raullenchai/rapid-mlx` | Apache-2.0 | milestone |
| `scikit-learn__scikit-learn-33168` | `scikit-learn/scikit-learn` | BSD-3-Clause | milestone |
| `scikit-learn__scikit-learn-33565` | `scikit-learn/scikit-learn` | BSD-3-Clause | milestone |
| `sciunto-org__python-bibtexparser-515` | `sciunto-org/python-bibtexparser` | MIT | milestone |
| `spack__spack-52244` | `spack/spack` | Apache-2.0 | milestone |
| `sqlfluff__sqlfluff-7617` | `sqlfluff/sqlfluff` | MIT | milestone |
| `sqlfluff__sqlfluff-7622` | `sqlfluff/sqlfluff` | MIT | milestone |
| `stravalib__stravalib-709_interface` | `stravalib/stravalib` | Apache-2.0 | milestone |
| `tobymao__sqlglot-7187` | `tobymao/sqlglot` | MIT | milestone |
| `tobymao__sqlglot-7457` | `tobymao/sqlglot` | MIT | milestone |
| `tox-dev__tox-3666` | `tox-dev/tox` | MIT | milestone |
| `tox-dev__tox-3846` | `tox-dev/tox` | MIT | milestone |
| `tox-dev__tox-3931` | `tox-dev/tox` | MIT | milestone |
| `ultraplot__ultraplot-696` | `ultraplot/ultraplot` | MIT | milestone |
| `vprusso__toqito-1538` | `vprusso/toqito` | MIT | milestone |
| `youssofal__mtplx-21` | `youssofal/mtplx` | Apache-2.0 | milestone |
| `zarr-developers__virtualizarr-979` | `zarr-developers/virtualizarr` | Apache-2.0 | milestone |

Counts: 64 admitted tasks in 52 repositories. Licence counts: Apache-2.0 21, BSD-2-Clause 1, BSD-3-Clause 9, MIT 33.

The repository licence is the one the admission job read from the repository at the image's
working directory; it is recorded per task in `data/bench/admission/records.jsonl`. A
transcript is published only for a task whose repository licence is in the permissive list and
whose dataset licence permits redistribution with attribution (D17); otherwise it stays
local. The database text of the dataset is never committed.

## Tier B tasks

The 15 synthetic Tier B tasks created for Step 2 (D25, R31; label "synthetic tasks created
after both models' release"). Each was built by injecting one bug into a repository from the
dev or milestone set at that task's admitted base commit, and lives in its own image whose
repository has no history (a single orphan root commit holding the bugged tree, with every
other ref, the original base commit object, reflogs and unreachable objects removed). Every
repository licence is in D17's permissive list; the source task's admission record carries
it, and the Tier B admission records in `data/bench/admission/tierb-records.jsonl` repeat
it per task. The 15 tasks cover 8 repositories (11 MIT, 2 Apache-2.0, 2 BSD-3-Clause):

| task | repository | licence |
|---|---|---|
| `psd-tools__psd-tools-593-001` | `psd-tools/psd-tools` | MIT |
| `psd-tools__psd-tools-593-003` | `psd-tools/psd-tools` | MIT |
| `conan-io__conan-19735_interface-000` | `conan-io/conan` | MIT |
| `conan-io__conan-19735_interface-001` | `conan-io/conan` | MIT |
| `vprusso__toqito-1538-000` | `vprusso/toqito` | MIT |
| `vprusso__toqito-1538-001` | `vprusso/toqito` | MIT |
| `joke2k__django-environ-592-000` | `joke2k/django-environ` | MIT |
| `joke2k__django-environ-592-001` | `joke2k/django-environ` | MIT |
| `databricks__dbt-databricks-1428-000` | `databricks/dbt-databricks` | Apache-2.0 |
| `databricks__dbt-databricks-1428-002` | `databricks/dbt-databricks` | Apache-2.0 |
| `itsdnns__docsight-437-000` | `itsdnns/docsight` | MIT |
| `itsdnns__docsight-437-001` | `itsdnns/docsight` | MIT |
| `pandas-dev__pandas-64104-000` | `pandas-dev/pandas` | BSD-3-Clause |
| `pandas-dev__pandas-64104-001` | `pandas-dev/pandas` | BSD-3-Clause |
| `oemof__tespy-921-000` | `oemof/tespy` | MIT |

Each admitted task's statement, bug patch and reference fix are published under
`data/bench/tierb/<id>/`; the dataset and report licence is CC BY 4.0 (`LICENSE-DATA.md`).
