# B11 proxy check (E-086)

<!-- sources: data/bench/analysis/s2-b11-proxy.json, configs/bench/step2/arms.toml, docs/decisions.md -->

Generated 2026-12-19T21:01:08Z by `tools/step2_b11_proxy_check.py` (decision E-086, read-only, no GPU).

**Result: PASS.** Arm B: 9342 main and compaction requests in the kept proxy logs checked; every one carries `reasoning_effort` = `high` and no reasoning-budget field (`reasoning_budget_tokens`, `thinking_budget_tokens`). Configuration errors in either arm: 0.

The B11 line printed by `step2 criteria check` is kept as printed; this check supplies the arm B request-body evidence because passthrough run records do not record the effort field (E-086; no record was edited).

## Method

- Requests are classified with `classify_entry` from the run-record code (`smallbench.step2.record`), using each arm's policy from `configs/bench/step2/arms.toml`.
- A configuration error (R27) uses `check_b11`'s definition: `status_class == "configuration_error"`, computed from the proxy-log entry with the run-record code's `is_client_closed` and `classify_upstream`.
- Per attempt the proxy log's main and compaction counts are compared with the run record's; a difference is allowed only for proxy-log entries marked `client_disconnected`.
- Each proxy log's sha256 is recorded and compared with the record's `proxy_log_sha256`.

## Summary

| item | value |
|---|---|
| attempts read (both campaigns, both arms, not-counted included) | 248 |
| attempts by campaign | s2-milestone 218, s2-tierb 30 |
| attempts by arm | B 124, E 124 |
| arm B main and compaction requests checked | 9342 |
| arm B effort/budget failures | 0 |
| configuration errors (both arms) | 0 (B 0, E 0) |
| count differences allowed (client_disconnected) | 3 |
| count differences unexplained | 0 |
| client_disconnected main/compaction entries | 17 |
| proxy log sha256 mismatches against records | 0 |

## Client-disconnected main/compaction entries

| attempt | arm | request_id | kind | in record | upstream status |
|---|---|---|---|---|---|
| astronomy-commons__lsdb-1349__B__0__a1 | B | 0be439049fe44421a4aa61a0fe48c5bc | main | True | 200 |
| avaiga__taipy-2797__B__0__a1 | B | 4c968fc2ceda4d4d9308f9cc0c214230 | main | True | 200 |
| avaiga__taipy-2797__E__1__a1 | E | 4acffab24d8e4c21a551b916b5d66812 | main | True | 200 |
| copier-org__copier-2646__E__1__a1 | E | 1f35ef0351a74504b5bd581ec8d690a6 | compaction | True | 200 |
| nesquena__hermes-webui-1818__B__1__a1 | B | 2399fc47a6bb402aa4075ad8fbbe957b | main | True | 200 |
| pennylaneai__pennylane-9298__E__0__a1 | E | 0a44c01ef0c74504b89bbc0285b5b4a1 | main | True | 200 |
| psd-tools__psd-tools-593__B__0__a1 | B | f96d0b32d85c42878a4aa5d7244451cc | main | False | 200 |
| psd-tools__psd-tools-593__B__1__a1 | B | 53badef88d4c48248a7464f87c695cab | main | True | 200 |
| psd-tools__psd-tools-593__E__0__a1 | E | be55e71e287341abaabedd5396706780 | main | False | 200 |
| scikit-learn__scikit-learn-33565__B__1__a1 | B | 082230f8b8ac4ca5803fb1ee34869b23 | compaction | True | 200 |
| spack__spack-52244__B__0__a1 | B | 686a549807be4c2dabf5fa96c7a5440b | main | False | 200 |
| spack__spack-52244__B__1__a1 | B | c68a8d0336d344af94497450bb876545 | main | True | 200 |
| spack__spack-52244__E__1__a1 | E | 5dd0b2fd40d84fd0a44dc6bcf6092fdb | main | True | 200 |
| sqlfluff__sqlfluff-7622__B__1__a1 | B | 5eee286cdf6c42f8aa20d5adb75a0057 | main | True | 200 |
| ultraplot__ultraplot-696__B__0__a1 | B | dcdefc69719240a8b1ef3fbe2b868019 | compaction | True | 200 |
| vprusso__toqito-1538__E__0__a1 | E | 0b3ce4588fca4599a1cbad5f36b5c510 | main | True | 200 |
| zarr-developers__virtualizarr-979__E__0__a1 | E | 08cf79ab1f3d4233bca8e578c1e30dc7 | main | True | 200 |

## Count differences allowed by client_disconnected

| attempt | arm | request_id | kind | upstream status |
|---|---|---|---|---|
| psd-tools__psd-tools-593__B__0__a1 | B | f96d0b32d85c42878a4aa5d7244451cc | main | 200 |
| psd-tools__psd-tools-593__E__0__a1 | E | be55e71e287341abaabedd5396706780 | main | 200 |
| spack__spack-52244__B__0__a1 | B | 686a549807be4c2dabf5fa96c7a5440b | main | 200 |

## Failures

None.

## Proxy log sha256

| attempt | sha256 | matches record |
|---|---|---|
| agronholm__anyio-1134__B__0__a1 | 488fc2353fd9534b3bfc63f443037e5873dda99ce5248af6b64d5713d4761d42 | True |
| agronholm__anyio-1134__B__1__a1 | 98ed94089082c546f43889c75e4c41342b79df03aa205e5e38c82fda4f2f767c | True |
| agronholm__anyio-1134__E__0__a1 | 01dd8ac584e93f1bc14d92ead4864cf7a14b81e01941b5fc16fbc99948815c71 | True |
| agronholm__anyio-1134__E__1__a1 | 901d9d1accf682bc33184d13a42c7280b77e58ea73d23e81e9a6bbf76d93627c | True |
| alibaba__opensandbox-426__B__0__a1 | e74ce039a817a6eda1418c6dc16d85884ed2e0f640a77d17c7c5a38ce34fd6ab | True |
| alibaba__opensandbox-426__B__1__a1 | 89f51d8da399a08253ef345e65c4695ef5ff5f84d453195f0425f861982e6947 | True |
| alibaba__opensandbox-426__E__0__a1 | 8b899463c3dc9bf8a917d73233b322ac3173d61f78fd4164a3682ad66334ef1e | True |
| alibaba__opensandbox-426__E__1__a1 | 431eaef85d527d20ebb9df11e15ee4be13edefee4e1d1b590c0252b44e6d8406 | True |
| alibaba__opensandbox-816__B__0__a1 | 1d39ffa7d60eb7a60f4fde18f3ffd58228d835efc201733b70db43e6ecf3fb5d | True |
| alibaba__opensandbox-816__B__1__a1 | f361fb619c5b5b164f4050dd77351fd27bfb9181efdb600c506b132cd6f1a55a | True |
| alibaba__opensandbox-816__E__0__a1 | 0c422f7dfa5d0433c5d030db642524352d31c141aacdc3cc40deeca3e257e124 | True |
| alibaba__opensandbox-816__E__1__a1 | ef16d8fb400a7e16d338dffe57977201f9f7a6bac8d3982abc2c251a42024e9b | True |
| apache__iceberg-python-3295__B__0__a1 | e4c56f9284aef0ed0b79c523877ab79558bbe0e314d6ccda5bc37181926bb1d2 | True |
| apache__iceberg-python-3295__B__1__a1 | a38eeb5aedc4bef50f624af2dc19a255b340e58d850d85fd1d5a6470e2a1a316 | True |
| apache__iceberg-python-3295__E__0__a1 | 55372b55d4668c5c4344d00b41b949a21aed960b77a624828c7b0137dff11e03 | True |
| apache__iceberg-python-3295__E__1__a1 | 21afc9b91781589d4999546725daa382d6b7f6317847119c843fd483d1f0c862 | True |
| astronomy-commons__lsdb-1349__B__0__a1 | 7210aa0ae24ca900f20540b99a69372d288505d747c92931914d4ca60200054a | True |
| astronomy-commons__lsdb-1349__B__1__a1 | 6d2bfeef3a674e9f02893bae31baa8e951d8e7e7ca03e03210e6625e0203cf0a | True |
| astronomy-commons__lsdb-1349__E__0__a1 | cbc7df547c9c5fc2d5d787add2bff45ba3b221b202f38fb0e74fb1d93652addb | True |
| astronomy-commons__lsdb-1349__E__1__a1 | 84203a4923d4e28607f25f71b425c848aec9378c2679063484b7b2c635e1e29f | True |
| astropy__astropy-19438__B__0__a1 | 53836cfe95caf18a0edb1dd42438d6556af83ea4bd1029dbfe76a08ca9fb5ce4 | True |
| astropy__astropy-19438__B__1__a1 | 2c0105c451f4695a087ed46827dfe01de5dd82b296b40e1d3a1bd1ef0eef9924 | True |
| astropy__astropy-19438__E__0__a1 | fe9519202596ca562683e1e228c0a2eb37577170644fca613e726ffcfc56db38 | True |
| astropy__astropy-19438__E__1__a1 | 8e1dcb66e807248d0ad5ed235e2cc767d8677b1f8833c5863b4a978afd997217 | True |
| avaiga__taipy-2797__B__0__a1 | 62b6c3c9bcdef25eb22717439e8f3032d42c516232b6e36d0f4412de158e0fc8 | True |
| avaiga__taipy-2797__B__1__a1 | 5f22d9ee9749eab1f0a3a306aa11cc3b3462774abbb2adcb1f7f64c5abda519c | True |
| avaiga__taipy-2797__E__0__a1 | e991b5d72cc048c19a31c5b302f07d42e0a527594acfcc5403018a76a73fc33a | True |
| avaiga__taipy-2797__E__1__a1 | 230dc5b09ec4c63826de23a544161546a0c240c6eb0c053bb56df0b0c181de2b | True |
| aws__bedrock-agentcore-sdk-python-279_interface__B__0__a1 | 69eed8c756aaf556397946b39ed449c8611e5eca0d7419d20b96e181d64a6ea0 | True |
| aws__bedrock-agentcore-sdk-python-279_interface__B__1__a1 | 39fba674f915b283b6262ddcf9ab77baed630e56294516cf54d5e983d4bd3daf | True |
| aws__bedrock-agentcore-sdk-python-279_interface__E__0__a1 | 366dd45f1d3bc78276f08c442772b5e5d5098fe26acf0dab775f4d8798bb5896 | True |
| aws__bedrock-agentcore-sdk-python-279_interface__E__1__a1 | 79c4fb9c42b39528feeb52b8fb31091d93ed2015b81680a0e265e96906482773 | True |
| beeware__briefcase-2651__B__0__a1 | 3a76719cc20a60de60d095d1f1d3a223f538caec4d9fff509168980716d1fb3d | True |
| beeware__briefcase-2651__B__1__a1 | c730bf6d83e5bf711f983abb6f417dde93eb34ef628a8007d59b415cf796a7fa | True |
| beeware__briefcase-2651__E__0__a1 | cda986d7902e11ca5aa196192e44f99e0253d9711c11c6972fbc45f7c4f6422f | True |
| beeware__briefcase-2651__E__1__a1 | 69b9fd9778878e97d12e851af10afe840d057c56a821577f77e4133c0497ca43 | True |
| conan-io__conan-19604__B__0__a1 | c826ec669a943a827e56e8ed74dd3094feaffaf7b7a11d0d04b41e1d7ad65eef | True |
| conan-io__conan-19604__B__1__a1 | ff869b61d2c10187160facf99ad7dfb6211936c26f81e534c58207a78c79dba8 | True |
| conan-io__conan-19604__E__0__a1 | afdc8e25ce271df3a59c13f384ba8cbb488e83ff954019e891ce188afbd076fe | True |
| conan-io__conan-19604__E__1__a1 | eb078679b04913d9531ff6669c7830fa3ad97d350ee6dfb742027c6ae568ff5c | True |
| copier-org__copier-2646__B__0__a1 | 39ab5081e55be40c861667c4a71aa4fd0278120e6efa1ed82cbaa102de279eba | True |
| copier-org__copier-2646__B__1__a1 | 5f0f72f0c2b084b3da6e3a68c3b839f3b3881a641bf8900a5028289ef3bc1293 | True |
| copier-org__copier-2646__E__0__a1 | 4db0be2d1b23c0fc9c363a2e1253aeee25c70b67c5288721030c704783f0ea44 | True |
| copier-org__copier-2646__E__1__a1 | fa0aadb9d130d9a302e44967a80ca280f30c7c2722cdd7cff0d8710d6b8193bf | True |
| databricks__dbt-databricks-1428__B__0__a1 | 070a291563dc3633f8b4aa3924a832a875500da6ebe67c1c4ecc3bb9ee924bbb | True |
| databricks__dbt-databricks-1428__B__1__a1 | ff189a1fbc6eb9b121b73b2c9662a4171dfbb6df7f2781e7b2e64540b8dc4657 | True |
| databricks__dbt-databricks-1428__E__0__a1 | ac3e906ae4a5c1a6965614ab190c02819e29afa9176908de7b7415c2c62ad87a | True |
| databricks__dbt-databricks-1428__E__1__a1 | 1a447a39327c3fbc20d123426029dfe640dd0829edaa36807dd81cd4abcd5d42 | True |
| deepset-ai__haystack-10547__B__0__a1 | cb5f20baca4c37c79ba650657bfd3550fd8c56b191ed74747fc724d11454b16c | True |
| deepset-ai__haystack-10547__B__1__a1 | 0250469400a4ffc07c48f812db0d83a28be7ac02378b360850f568c66fc4366d | True |
| deepset-ai__haystack-10547__E__0__a1 | e157b6631fba96c24d126e801d6e55fe1d47e4fd877689c343802c6533bbcb23 | True |
| deepset-ai__haystack-10547__E__1__a1 | 0f54238adb23136d69378625bc665bcd604fc29c482c780affc5d89aa7653724 | True |
| delgan__loguru-1425__B__0__a1 | eda35e9238e3ebef6f027c8a62f660addb1a243a2642fcc42e5dad7f8801956f | True |
| delgan__loguru-1425__B__1__a1 | 1a78a134e108a57d39711643ed1a1f6fe394c1056d6a1b7d4efa4fb6b3fed6fe | True |
| delgan__loguru-1425__E__0__a1 | ee314aa319069fd07c79d7985c9a9a8a587ca869b2cc858993d950108dec4daf | True |
| delgan__loguru-1425__E__1__a1 | 090042b3383441085ade992fc22554b4d4295d7c9b3372315abd0689f48ab87c | True |
| deltares__hydrolib-core-1049_interface__B__0__a1 | 09165e095ec5f74e252b70516e0ce825123d293337dfb3b5e3e35cbde56d3b59 | True |
| deltares__hydrolib-core-1049_interface__B__1__a1 | 5f7a960d3d17488c63d100e26f10ff496a733b8e7935591fb2c4e7604122c61e | True |
| deltares__hydrolib-core-1049_interface__E__0__a1 | 9f30f16014640e1b47f11a3a6442d90febe91433c81f381459dbb6b0dfca80b4 | True |
| deltares__hydrolib-core-1049_interface__E__1__a1 | 15a76143b0b08b1e93ad8f3d90708933b8817e125a1a23b6ba4b5558cb4f2df9 | True |
| idaholab__montepy-882__B__0__a1 | 6568ba49e45ae381402ca78c3d66169bc0f0f5f9988600c0ac0d18a2a17f8495 | True |
| idaholab__montepy-882__B__1__a1 | c84e50fb68909c5ef47fdca65b96403ba06f99e777dcc6fcc4ac6a65702ecb1b | True |
| idaholab__montepy-882__E__0__a1 | a2244b962e5f415d4e1b5ec7eab029e58ba434603e18bf26df58a58002fe3a21 | True |
| idaholab__montepy-882__E__1__a1 | 4ab5c4f067db4b99ce536ba7f5a19d575049118e82bc7e1ceb047450670870b9 | True |
| itsdnns__docsight-437__B__0__a1 | 8dc30cae3548d0896ba0005eb78b2d1901bdf80cf4d2a4d95d4a9f4fb10e5eee | True |
| itsdnns__docsight-437__B__1__a1 | 667d8d431e2adf93849dfe0f0dcc925ede449339a252a15eb0312fd0b94ce7ce | True |
| itsdnns__docsight-437__E__0__a1 | 24fe5ec780994568a54d9dfb2718d883f20149e6d5444558f84b73ad8fc956a0 | True |
| itsdnns__docsight-437__E__1__a1 | b30ba2919aae92032ec112760ef31bb1a2045e9186ecb991f24e2e519c66f37d | True |
| jlowin__fastmcp-3235__B__0__a1 | 7ccb8343776a83ee0a5e117c293ffcf296ce1321ba62cf7f8690057a29d2f31d | True |
| jlowin__fastmcp-3235__B__1__a1 | ebe81e25a32a2b5787b91fc35d79c242e049188dc4eabcd3ed172df4aec31710 | True |
| jlowin__fastmcp-3235__E__0__a1 | 474da3323de646493ffff45b085f25d010808629f0ce3ca4ee42727deaee6b86 | True |
| jlowin__fastmcp-3235__E__1__a1 | 029fbc7705a334eb8a32258e50f77d61cc79e1d4c889ccd37dc70c46d2ad4de6 | True |
| jlowin__fastmcp-3237_interface__B__0__a1 | 621e7f131f643596f32dd57bd01ed144a404f3162ac40243d40c849c475fc271 | True |
| jlowin__fastmcp-3237_interface__B__1__a1 | 5f178c30e9d30bc57e157c1dcb33ac47c817028fb3d3dae679488aa05c722990 | True |
| jlowin__fastmcp-3237_interface__E__0__a1 | 61dfd46f09c9640bc3534999d806dc1c35491d1b7b26a96f2748225ec8ed26a3 | True |
| jlowin__fastmcp-3237_interface__E__1__a1 | fc5909ea13d17ee763c400197a8c9eaa4ca4fd2f4aebb301a4abd520dfee7086 | True |
| joke2k__django-environ-592__B__0__a1 | 67e164a73c3d17730219160c2d3f680fa692b98f6758b57e4b2c69ee5ac85b97 | True |
| joke2k__django-environ-592__B__1__a1 | 048aa6784db10dddbdb14f86676131dd94c0173d3acce59c0518f0d1d63dd66f | True |
| joke2k__django-environ-592__E__0__a1 | ce3deed2909e3c3ed1115f3f1c2cd27c04077a9c04274d889f92125ee1f0ae02 | True |
| joke2k__django-environ-592__E__1__a1 | 7794241a47fb379ce71604e5d52f0ad3d2277c57344cc93841f91f17d6eea8cf | True |
| jsonpickle__jsonpickle-588__B__0__a1 | 3f191e1ce2f7bbcb03256ac321917b9d37bbe33f8e64dabcb98760f80672d85f | True |
| jsonpickle__jsonpickle-588__B__1__a1 | 1525c76460352059cbeaac8673aeccef95dd1750e04976a5e6de2835ebb90570 | True |
| jsonpickle__jsonpickle-588__E__0__a1 | b5ab438292f9ba408bd286b4f01845bf793a0636312d8f258e2828855dcd9808 | True |
| jsonpickle__jsonpickle-588__E__1__a1 | fca8e097a27d172913add8e1b286e806e256cf96da4bb33a555d2dc24b134f54 | True |
| keras-team__keras-22138__B__0__a1 | ee01279c8c94a2638abdb93e7930b11991971c2b10f77a1d5f7c8fdc6ab82f8b | True |
| keras-team__keras-22138__B__1__a1 | 5404786b86e66f2d3f00f7c53c5e67dc19d0dffd7e29e635c9bf9029a223d4cb | True |
| keras-team__keras-22138__E__0__a1 | 4d87789d30cc708e425433eb7ecb26dc9368de6160391796ffe6191288945e0b | True |
| keras-team__keras-22138__E__1__a1 | 11657393157dda49a219df8abf6a3f2d9f6a4938aab9e5404ea9bfe983124c42 | True |
| koxudaxi__datamodel-code-generator-3046__B__0__a1 | 138e493e2fdeb38c548ec2772596f56ee06f61e4625f9e855bf3622a4c32f02a | True |
| koxudaxi__datamodel-code-generator-3046__B__1__a1 | 836869f17c877d378dc8f0acb1f1ecf186a29ed76b1d1d80bd6e31d1ce9cc60f | True |
| koxudaxi__datamodel-code-generator-3046__E__0__a1 | a9cb462f3d97494946c5ccb951b52facd3f7784f6a524785092d04ba2f87b01c | True |
| koxudaxi__datamodel-code-generator-3046__E__1__a1 | 90d401d2b4bc5aa4d0a7cd4bfb62de129ecb3bed9233c3d8eda967f978b2bf85 | True |
| marshmallow-code__marshmallow-2925_interface__B__0__a1 | 5e0788efb6d185ab8f37758b03329060324629a57e2facfadfc72aa698d8ee70 | True |
| marshmallow-code__marshmallow-2925_interface__B__1__a1 | 5cd2a8ad3b481820dc459596c86f5b966e7041fb75d8e8d2785eaf007362eb52 | True |
| marshmallow-code__marshmallow-2925_interface__E__0__a1 | ede7c5e933e8dd80f14deb3a7a737c9fd340b90da631c36e9e4342645e9f9558 | True |
| marshmallow-code__marshmallow-2925_interface__E__1__a1 | 91998a9515979dba41a3c792ef88a801d7ca6f1584654f501b9f8bb309d70a4b | True |
| meltano__meltano-9950__B__0__a1 | 6d28d4b300baef02b6f62039ef312d744d1e8b4118c52397bbbb8373aeb5f9a4 | True |
| meltano__meltano-9950__B__1__a1 | 6030d006096c7bdeedae909f5292db7d4e85676754be7a0849f65693cfc8a584 | True |
| meltano__meltano-9950__E__0__a1 | 53fd8338b308158ba379c4340dd8f54ddb956b94e5fd640614fc61df70bdaba0 | True |
| meltano__meltano-9950__E__1__a1 | 9510c7b0b134b3cf2cd9c303145fb3c58fe748be66462d08e3dbfc406802270e | True |
| nesquena__hermes-webui-1818__B__0__a1 | 27c344c0394764dd9f45cf8b2b6591263d72959735f959ca470695a7b431fef4 | True |
| nesquena__hermes-webui-1818__B__0__a2 | 42337a33716e696f462229754a9e0b83d8ae0cbe31d2136d1a983a30acfaeb27 | True |
| nesquena__hermes-webui-1818__B__1__a1 | cf0d68c3acf241c53ae47cce1bd08508db8dd3c1ad458069979f2a0017ef9326 | True |
| nesquena__hermes-webui-1818__E__0__a1 | 4e8d93522b55c5a2ee551719f040ed2d6353be588248f21308904c58b612606c | True |
| nesquena__hermes-webui-1818__E__1__a1 | ebc23d9acd9c5fe8691d7734660191113288187c896254e2695c3305f6c2cbf5 | True |
| nesquena__hermes-webui-1818__E__1__a2 | 78ad56426d3efb63fa0983a945face8a448ec6df260cdef403626df253a5fd00 | True |
| nesquena__hermes-webui-330_interface__B__0__a1 | a6d260024ed6f1b48b47a2a7a76ea7eeccacc5d6b07eed4711be85cfdae40aa1 | True |
| nesquena__hermes-webui-330_interface__B__1__a1 | 9e3a8562b13830aa5dc93459bb87b5fb9fd8f048b41f90956a0d6367f6c6316d | True |
| nesquena__hermes-webui-330_interface__E__0__a1 | 6fff63b839089d803bd5794ddb53014f0a8853befdca7dae94695719ea18c94d | True |
| nesquena__hermes-webui-330_interface__E__1__a1 | b20dd69b683a998949d698f688cc716a26d4ad8774659d5955842c193269729c | True |
| newton-physics__newton-1653__B__0__a1 | 490204c54f00c6f19e3ca18c13af4218096073ae2a841dac5a4387b4515edc17 | True |
| newton-physics__newton-1653__B__1__a1 | 29579b7be1c9d2a5c7c7e03773b9ce25ff3aef4b8a2b6d0f344ea32e129f887f | True |
| newton-physics__newton-1653__E__0__a1 | 70243e60bc1df1df2632bc0de10729dcd265524f767dc7f5ac3d923d896ee945 | True |
| newton-physics__newton-1653__E__1__a1 | 0b0f8d1f573e71e6632cdcee816fd03f851feb35fb725cda2abca66a394ff0de | True |
| nolar__kopf-1225__B__0__a1 | 0a814384cff3b832e354a97ce93d41eb4080b3387948c8a95e32ea7e9ee972f3 | True |
| nolar__kopf-1225__B__1__a1 | cd8dce173468f66f2a0465a4005fb9c6aa0d49fd4ae6b0fc286875945532db8f | True |
| nolar__kopf-1225__E__0__a1 | e426cc48e06b7b85baf11b4cb8526a9ab4f167e3f0580b948376c92cd4e29761 | True |
| nolar__kopf-1225__E__1__a1 | 1e3569b2b3f801a2d97cc724440196bda5020249f3df7017bd3f4b743b6200c4 | True |
| omni-us__jsonargparse-839__B__0__a1 | c34d6b5b9ed26073bfb8981e3e7b6d64f28aeb91060a71cf8aae30384fcac98d | True |
| omni-us__jsonargparse-839__B__1__a1 | 47bc7ea024392b148678cf708711801fd101f64229ea76fbb496c1c4a642a682 | True |
| omni-us__jsonargparse-839__E__0__a1 | 8efd82cafd1f7f9be342cca1240a7e9e86631c85248ce01eb0e986b03b897970 | True |
| omni-us__jsonargparse-839__E__1__a1 | 7c069942159162a73a4948649ae8cc3159172c176c64677b2e369fb5ee668c62 | True |
| packit__packit-2684__B__0__a1 | 759b4dadb2515aae2a27cdff7bdc205a973ae37b129fcece1dbe8d16ff7e4c10 | True |
| packit__packit-2684__B__1__a1 | 49d23fb29e3e9ddd7bb1de747bdd35f17debc62ec7b26ed4ff17524902ec3959 | True |
| packit__packit-2684__E__0__a1 | 7f99bbce0e069daee3c832694a46d7bd6ebffd898359ce74eb7219cbf61a64b0 | True |
| packit__packit-2684__E__1__a1 | 168a0370f39c99e8d78db888627148fa4d0c4076d730ba8224456bd2419daa7f | True |
| pallets__click-3239__B__0__a1 | 3784193f4a7012280ce52247a6d752d9301fd289e1f6ee0848c11a3c1120d837 | True |
| pallets__click-3239__B__1__a1 | 1438bd4b2c59a7ec90d018ead650ba22abbf1fa32025c8ba9578f5125a6bc67c | True |
| pallets__click-3239__E__0__a1 | de9277bad0612233dde029ba6f8366be0ac9da05aae43e1c9f544ab2a553c532 | True |
| pallets__click-3239__E__1__a1 | c417a94a155ddf832438488cd868b333e62db2ce8b72007ed8f3fd03d164ded7 | True |
| pennylaneai__pennylane-9298__B__0__a1 | d2d02241cb2fed28426d33d5ec3810ea6ffbdce74c179883edd330a554a081cd | True |
| pennylaneai__pennylane-9298__B__1__a1 | 43dbbeb27fa89589249b275dd61fdc16bff952bdec0e00b0a0f6bb020a5b198e | True |
| pennylaneai__pennylane-9298__E__0__a1 | 61537853fe27b192c761de33d7807dba0b124e6058a22e5c78e20db9ec1b0461 | True |
| pennylaneai__pennylane-9298__E__1__a1 | dcdc14f7a144ec419adf10199a9cbf0e6d3f70a73980299ba262247b7da82f83 | True |
| psd-tools__psd-tools-593__B__0__a1 | 536c8bde97fb13388b81e3ac5b525b52cec4b058d63f1cba2f0749771e7e712b | True |
| psd-tools__psd-tools-593__B__1__a1 | ae4dd9ed7dfcc7c2c04f33c70ed46a3547c65046e2f16183cb2c9f9c9466d851 | True |
| psd-tools__psd-tools-593__E__0__a1 | cd463444573bcffe683a11507fd345e6b68d9b4826a65b7df3c41bb9f16d84d8 | True |
| psd-tools__psd-tools-593__E__1__a1 | f519b6d3d749715d4d20a8a39ee1200f6de6a56813ff3bb1ac51358dc2ccd7e1 | True |
| pyinfra-dev__pyinfra-1665__B__0__a1 | 5d1ba8ea76f7b48e00dac4541c2ca33bcd03bdb1027a94a13fe5fe09177b27ce | True |
| pyinfra-dev__pyinfra-1665__B__1__a1 | 79d3128f1c55321e1793359a84a69bb8fed958e9c92296f0c24b148343de7389 | True |
| pyinfra-dev__pyinfra-1665__E__0__a1 | f0327e1c37fb193d59b01ec3f370e45fc62b298b6222761f4469f2624b4c5ce2 | True |
| pyinfra-dev__pyinfra-1665__E__1__a1 | 5d8c7eb6f0615bcdefe014afc077023f132a817ca640ba2950a8cc1b04ba1868 | True |
| python-markdown__markdown-1587__B__0__a1 | 4489ee1ebd96737a78c264c59c24033b758fffbbc205becfaa93fe674369a09b | True |
| python-markdown__markdown-1587__B__1__a1 | d10f005a79d733dc9cb2785b156a159b00fc16f6853cebfbea127ac7d5290d18 | True |
| python-markdown__markdown-1587__E__0__a1 | dbb65743386a654c57a04e5632de57aea9421b722264df9bab2d1bc98595d7a2 | True |
| python-markdown__markdown-1587__E__1__a1 | 435913bc85c1080b664af943be3dc7c13e22dbf3ae973d9c6dcde8966f4d68fa | True |
| raullenchai__rapid-mlx-227__B__0__a1 | c8bcaaa7d6c45b8f8cbe4475d42ecdd030f6ad58abf8b331fda16fc574e10cad | True |
| raullenchai__rapid-mlx-227__B__1__a1 | 5e14f930c3c60e7754e94c6e22d59346c34199fff963d89148ca7b50ff637842 | True |
| raullenchai__rapid-mlx-227__E__0__a1 | cb619ff9affaa61f6731b3d144d11a4e88adc91f4fcd851562f2c58482c611cd | True |
| raullenchai__rapid-mlx-227__E__1__a1 | 4bc33b58451efe807572cd4cc4cc9585f07dcb37f4dac0f3e9794f2c6b1875f4 | True |
| raullenchai__rapid-mlx-289__B__0__a1 | 5155c42506dd444beaa10b88c6edd609260e07c11d8ccce8971b6dd667a20f1c | True |
| raullenchai__rapid-mlx-289__B__1__a1 | 7b629dbdb4156e6b1047399d87f0c430788cdf2d7ffd74f083d58cdb0ca278ae | True |
| raullenchai__rapid-mlx-289__E__0__a1 | f30eede9633c8f5cd4c31724caf63d9cec5f8df38fb7d841d16e00079d8dcc20 | True |
| raullenchai__rapid-mlx-289__E__1__a1 | 659aa79a989db695e3c027494f28ef56b39115ffc5b71ce400b517b592b073e8 | True |
| scikit-learn__scikit-learn-33168__B__0__a1 | 0f7bb934599d2cf231323687a496600aada36afe4470a19b6b4ce96c1bb9115b | True |
| scikit-learn__scikit-learn-33168__B__1__a1 | cf7afd2b32ea736fbc30b68e5c76bb90bcbaf4ecff701e21ac8c053bee4b558e | True |
| scikit-learn__scikit-learn-33168__E__0__a1 | bb7fd4fea0049f9489d3dfd0b93c4e57b80c2bab43e65f8e1333cc916a2b9e2e | True |
| scikit-learn__scikit-learn-33168__E__1__a1 | 18ab0841767e921dd38a61a34a0491a99a45ecd4ba1a548e6c960a1eae094a69 | True |
| scikit-learn__scikit-learn-33565__B__0__a1 | 333ef84ec2824233c2aecbc634b73d239dde75fdc97278cb6fb406e7d9df88fc | True |
| scikit-learn__scikit-learn-33565__B__1__a1 | 4fd9b311b1ace0a42858aad7d6ed1804577fb3c1c0861faff5e0d25b49971743 | True |
| scikit-learn__scikit-learn-33565__E__0__a1 | e5c68de5a8740600790cf15a623dfd989e31f00d566824c9a34eba057e119487 | True |
| scikit-learn__scikit-learn-33565__E__1__a1 | 2eed82c46d44f192d94ec936ded30a661ef4ca7fc290506c3daeee85dde9e668 | True |
| sciunto-org__python-bibtexparser-515__B__0__a1 | d64a765a4fc61626df73314334be2bbbe432d9e39b06149d759d9e32171da078 | True |
| sciunto-org__python-bibtexparser-515__B__1__a1 | 90414cc7aae5496377a08da90f61e84b45daab490cf33394321101cdbf218aa9 | True |
| sciunto-org__python-bibtexparser-515__E__0__a1 | b74a8a1ded5b5b3bc5786a9fda37244881bb0b5489462ef55861c37448967e1f | True |
| sciunto-org__python-bibtexparser-515__E__1__a1 | 290595e4fc6519218a9ad93daf5e1cdfe193fb436179ce7d9cdbd763798aa61b | True |
| spack__spack-52244__B__0__a1 | 38ca283f28c439098b261353a597e6fcc1824fec8d5f4ca20b22678041202b23 | True |
| spack__spack-52244__B__1__a1 | 63d7b1ddb5721d6a610e72608869c155adc64c922756c101187cb8fdd8c4fc42 | True |
| spack__spack-52244__E__0__a1 | c98ff03fed4ef88eff76ffaa34715d4c51be4e7c83a1dad9209db27a6fcbac98 | True |
| spack__spack-52244__E__1__a1 | da75f8b4a4e75d8d0242b8c50319e83d3f57727b72a8b2e97c08fcc7ef7abfc7 | True |
| sqlfluff__sqlfluff-7617__B__0__a1 | fb7574df36b75a21aa0c0d239905f9c859725f946b1cfe3d36965c2f308c3291 | True |
| sqlfluff__sqlfluff-7617__B__1__a1 | 96edae65c6ddcbcd6c97684f237a3766c0d5c4f46f1e49be261638bd6756fbfc | True |
| sqlfluff__sqlfluff-7617__E__0__a1 | 982171b409e3cc23080d45ce887863dfb06ae04a270a8f9b74178651a3e639c9 | True |
| sqlfluff__sqlfluff-7617__E__1__a1 | b6d9334a0e41ae364f2ec864aeabd9152636e88d1aa151e33d67daeee3f843e2 | True |
| sqlfluff__sqlfluff-7622__B__0__a1 | b2aa9cba6bfda5c1957fd0b694be5b8b48e23e667a1afd23dde38967d39485e2 | True |
| sqlfluff__sqlfluff-7622__B__1__a1 | 6d4b5c200f50132f6031b0029454dd27ab985609c52b9d08307867ce9f009e65 | True |
| sqlfluff__sqlfluff-7622__E__0__a1 | c3a7bb4ed6f9585a4c03b5f57fcabe6e4c6886a90383eea6f829f185de4f9045 | True |
| sqlfluff__sqlfluff-7622__E__1__a1 | c74d8fd4c1e1f46efdf6d5cecf639bd418a8b3880b380691e613ac3f02b18d03 | True |
| stravalib__stravalib-709_interface__B__0__a1 | 64d4d15aa5069ce0bacfe85a6ab103143d3aee02dccdc46097c7d0d88a671b32 | True |
| stravalib__stravalib-709_interface__B__1__a1 | 423f6b3b6d4c8e58994d1bc51be3cf4a34c810ce71c36df57083fd4ff74c8b35 | True |
| stravalib__stravalib-709_interface__E__0__a1 | 2d2c4ee34ef9d00a2b2c0c0267eed40d0906f1fc4f4637f4298019ef925fa8de | True |
| stravalib__stravalib-709_interface__E__1__a1 | 5bb26a949d3b5723d4507603c6689063c1ac07dc6d810e78b430ed2fab24350f | True |
| tobymao__sqlglot-7187__B__0__a1 | ecd5daf176cbf019fd7c98541dda838cff99de3ee188af9367ca44eebd11e2ee | True |
| tobymao__sqlglot-7187__B__1__a1 | 7256df0078f3a3ef80a7ce2a973699aa732f90b2c7b9306786921d95b81f154b | True |
| tobymao__sqlglot-7187__E__0__a1 | 3a6dca60b155dd038759726c137f863217bc79a9b9ef3ebf83b53d0b448e00ea | True |
| tobymao__sqlglot-7187__E__1__a1 | 0ada697c78f61230dde70ffad39b1f23bbfec187616bb5a0ff1bfc2ce9337b63 | True |
| tobymao__sqlglot-7457__B__0__a1 | b46bcb541203c803bbcc85c02d3efcc3c5c90ee2fa79fe5d20f1fff17ccbbb4c | True |
| tobymao__sqlglot-7457__B__1__a1 | 9d40d139a27e0fd3a4dc7eb32a7ef2902daf91ec9c4e1a33da3f7a50825c45b3 | True |
| tobymao__sqlglot-7457__E__0__a1 | b52bb806d6787c82f8dd57a448c4263fbcb0d731c37f80a41e9efb4953c73450 | True |
| tobymao__sqlglot-7457__E__1__a1 | bdf6ba450997325afd2b073c9ee37dc7096f7d2ab7575ef2b95d1c7f6fceda9f | True |
| tox-dev__tox-3666__B__0__a1 | 1467e5680e54dd2f1e1b7e02281225eb7813adf8e433e55b69472a5bad0fa488 | True |
| tox-dev__tox-3666__B__1__a1 | df9d9f1df0fa0525b5ece16ad256279773b20e7bd629757216bad8726aa0f4cb | True |
| tox-dev__tox-3666__E__0__a1 | 96e065988f6f3a0fcc388c402120e9913a2ba06d067abf0061e65a70cff55f24 | True |
| tox-dev__tox-3666__E__1__a1 | 7790c8162d4cfe9bdcd3136bd6e43c6492ad4b57e23e4992028bb3107ab9cc74 | True |
| tox-dev__tox-3846__B__0__a1 | ff1a4b0a7e7ff5dc7395f171e7b0a019d0ed7e4f3cb097074018fc7b4719f5fe | True |
| tox-dev__tox-3846__B__1__a1 | 99360b8679dba94315fb097ed17ce2cf14b2bcd2ff810e6ebbbf434920a2933d | True |
| tox-dev__tox-3846__E__0__a1 | a98d66e9364ca4288fa30f71198d805d03a48f863cbb211a506d112298f80331 | True |
| tox-dev__tox-3846__E__1__a1 | e0381875fec487ff5f422e179be9aa4783468d6d140fe368b7a7b129affa6830 | True |
| tox-dev__tox-3931__B__0__a1 | b4246990ed6a09bff6de889585ad6b93fb8074fd21eeb242cbb2147bfc40b1a9 | True |
| tox-dev__tox-3931__B__1__a1 | 467d3f807562617d7000d9747b1b7a49ff1f6e46594568a4578680ab09485d5f | True |
| tox-dev__tox-3931__E__0__a1 | e203411d994f0cd9f29c8aacc5f721d54135c3be4a7693cbd63f00fbed79f44d | True |
| tox-dev__tox-3931__E__1__a1 | ffef74e09d6247676adae6dc6937a1cc825d56c8d9c5b93f755b5eb7d1d966e6 | True |
| ultraplot__ultraplot-696__B__0__a1 | 624f8553b3c9adcc922ac19d1c3088104e755ec2cf30e8b009a2c36d3b4aa408 | True |
| ultraplot__ultraplot-696__B__1__a1 | 62fa8abf200c43286309f129523e24573c821580e33410fe725c37d5221cb364 | True |
| ultraplot__ultraplot-696__E__0__a1 | d3d7e4f0987fb84977e671d120f5794b50f51bc0f8a796b6150d05686fec0db4 | True |
| ultraplot__ultraplot-696__E__1__a1 | d53063aef0400242ff714e795f5b3c06f06e8c66c5a04bd9ed8a471e33ce6eac | True |
| vprusso__toqito-1538__B__0__a1 | f8e0c0d32b459ea7c5fcc4ff9f88f90adab0f7490f629ec2c5704c680082a20d | True |
| vprusso__toqito-1538__B__1__a1 | 5f82d62eb23521f8c77aacd003ca16e716ae14e274f7761922091669ffe4afcd | True |
| vprusso__toqito-1538__E__0__a1 | ba84b8ab088c28622d6f9441477cd8c2f5fc6eb4b39fb087c33fab11b01b66de | True |
| vprusso__toqito-1538__E__1__a1 | 0b0b5ca20715c7d7059e3f5492002771babcbef529303265a0e432a0cea13e5a | True |
| youssofal__mtplx-21__B__0__a1 | 7076ba5633845d79a2c2e091bb5223ac3444b922067455cb964aa305b680599d | True |
| youssofal__mtplx-21__B__1__a1 | 4ac3a38c44d81ce481b370a0379ea1460422c4c28d7450ce4252db5bbbf01763 | True |
| youssofal__mtplx-21__E__0__a1 | 7683272c3e3da368014639839344cf8739b7a9a23922dd1765286957bdf212eb | True |
| youssofal__mtplx-21__E__1__a1 | ce64f3857de18166be3b2c0b28dc4706b14b03b4f30b837ae9ba8a52c164fbed | True |
| zarr-developers__virtualizarr-979__B__0__a1 | e5ed5487e2a9692ec04c9d328173d8e43a896c8ff7171ad67dd60ba660d82608 | True |
| zarr-developers__virtualizarr-979__B__1__a1 | b9ad364b865a87824509763cf386f5fbc31432c8e7e4ad6dc1a37bc1ef2fde9a | True |
| zarr-developers__virtualizarr-979__E__0__a1 | bd471941e76b91fede8d4da089519e3c89f6ccb224d71630a7bef7f87fd23d52 | True |
| zarr-developers__virtualizarr-979__E__1__a1 | 237cae91cdf43640fc036f41b148480fe626105aca8b63ec46171e432c953d75 | True |
| conan-io__conan-19735_interface-000__B__0__a1 | 18a4c0fc13466b7bf63264542dadcb3ecb2b7f15837e53dd53370b65cd226fa0 | True |
| conan-io__conan-19735_interface-000__E__0__a1 | a4730ed5c091448fce728fd1bc8eb8974b39a10e3018caa459f818b8cef133e8 | True |
| conan-io__conan-19735_interface-001__B__0__a1 | a17c22eb45ad960a72d9fa2e9d2e4b7afc1afed7226bf133a45aaa7c3d78f389 | True |
| conan-io__conan-19735_interface-001__E__0__a1 | 6a13940021519c3f13c774e8d683768bdb7ac2fd029ec59ba5b6ffa728387ac4 | True |
| databricks__dbt-databricks-1428-000__B__0__a1 | 28817d129e870bb86e58eb9fdbac847c5dcc4d8b974b09469b4730a8c5da4719 | True |
| databricks__dbt-databricks-1428-000__E__0__a1 | 84c0ad0925bccb90dea562399ecd98da4f53f648326b6b8041b7ecfab982793f | True |
| databricks__dbt-databricks-1428-002__B__0__a1 | 5ecac0a0d717443c3cb956de0c0afa5aedd56e3b272c3a38d89937edd9cf9f2d | True |
| databricks__dbt-databricks-1428-002__E__0__a1 | aedfe08300a7ff8bfb855cb8f1236dbbe8af10e48c9af0f5dbf8f3992a309bf9 | True |
| itsdnns__docsight-437-000__B__0__a1 | 11ca197f90fe08165c217c8988fddad4326ac8fb5c628dfb8e6f46ccccc72829 | True |
| itsdnns__docsight-437-000__E__0__a1 | 828d929a75a2e4610099f8a2327cfe83adc14aeabeac6ad93a98d6a5d3ab8cab | True |
| itsdnns__docsight-437-001__B__0__a1 | bbb7042faa0803433cbc4b0b9d96ed801df076be754cb86421dbcf520663b2b7 | True |
| itsdnns__docsight-437-001__E__0__a1 | d9f439239e36a7ffa6266ed2561f02a5ba2103aa8a2aa46128988a6464f442c2 | True |
| joke2k__django-environ-592-000__B__0__a1 | 4f3d952a1d2de32931cbb7044a5e0dd1c39316702cec2fc3a8c8fd8b736bf85f | True |
| joke2k__django-environ-592-000__E__0__a1 | 6171522fc27ade19e0ff69b5f3d057ffb460a94cfd348f66e14940d3d0d13091 | True |
| joke2k__django-environ-592-001__B__0__a1 | 04f765cfb2edaf25ff65b0db4faf44465a88d20b48cc1d9fd8033515c7bae060 | True |
| joke2k__django-environ-592-001__E__0__a1 | 5ce0d1be398155a689822262216c452fd3a2e95808941550a00c012ab1cb6e38 | True |
| oemof__tespy-921-000__B__0__a1 | 8a600fd7f17137fe47982e98bf16b57de95a5d80d194519e37c0be8dabd41944 | True |
| oemof__tespy-921-000__E__0__a1 | 04afa37b498e57f8a9c594872ca13efa30727f54d4bcaecc1c65bcda03d4ef69 | True |
| pandas-dev__pandas-64104-000__B__0__a1 | adc0118cb37f71811026830db648fa1ccd9c324104c048bb8a8da2047adf4c7b | True |
| pandas-dev__pandas-64104-000__E__0__a1 | 10431273e8ba8cb7a57c2d260632bf66109fda673d44537930e1d24b3e724423 | True |
| pandas-dev__pandas-64104-001__B__0__a1 | 6b89c2693b303fdea7010d019ab4afdecc174041c2460d5cfb9ca27792cae9de | True |
| pandas-dev__pandas-64104-001__E__0__a1 | 99b7e3b56aa3f41534c2202718f58c19566257a652ef4d041ccbfd4d5b69c29e | True |
| psd-tools__psd-tools-593-001__B__0__a1 | 2a440f06d20b1e591e358b2dfd156d1f821d92db4c390d7c53e7c00cf48897cd | True |
| psd-tools__psd-tools-593-001__E__0__a1 | 3bf12df65d82537b01a2d90bfb9f7030ccbf4c7ac4598ce33cc58d9649139d73 | True |
| psd-tools__psd-tools-593-003__B__0__a1 | c1ea120d272788f2a8edc740ef059fc309839b50d0f628ec962efc4f25e9c918 | True |
| psd-tools__psd-tools-593-003__E__0__a1 | 8558b13f1b155d869de86856efb6b045dbf0a5ffeca8c5945bab91a77c77835b | True |
| vprusso__toqito-1538-000__B__0__a1 | 8e56682d562a83fae8c4010e9f87baf46a616212e5e8deb07725b47044e1f1e1 | True |
| vprusso__toqito-1538-000__E__0__a1 | 193f4a20c99ec41d63a921c21425183c60ee02cf87ebc2f2e95879006633edde | True |
| vprusso__toqito-1538-001__B__0__a1 | 2eea24ea5d0bf9e396c41854c1ee9f45bbf71fe49ff9d46f01be3d01493089a6 | True |
| vprusso__toqito-1538-001__E__0__a1 | 006f2be448801b52730ebe2171d5225423ad23a4cb5bae3bf1ebc5f7ec5f33c2 | True |
