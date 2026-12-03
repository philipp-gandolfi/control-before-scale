# Release 4.0.2 · Kinward Freight Control Tower Build Kit

Gandolfi Insight · Nov. 26, 2026 · Git tag `v4.0.2`

This record ties the evidence matrix (BK10 §5) to the exact files of this release. A file whose size or SHA-256 differs from the line below is not the reviewed file. This record lists every file of the release except itself: 53 files.

**One command checks them all.** In the kit's folder: `python -m control_tower.kit verify`. It ends with "Result: all 53 files match release 4.0.2." Files that test runs or setup runs add later are named, not failed.

## Checks run for this release

| Check | Command | Result |
|---|---|---|
| Files against this record | `python -m control_tower.kit verify` | all 53 files match |
| Kit consistency (S1) | `python -m control_tower.kit check` | kit consistent, 0 problems |
| Tests (S2 to S5, S8, S9) | `python -m unittest discover -s tests` | 69 tests: 68 passed, 1 skipped (IPv6 not available on the build machine) |
| Lint (S7) | `ruff check control_tower tests` | 0 findings |
| Types (S7) | `pyright` | 0 errors, 0 warnings |

Power Fx, M, DAX and the flows are reviewed line by line (BK10 §5, Reviewed); their runtime proof belongs to Kinward Freight's testers and is open until BK07 has passed.

## Files

| File | Bytes | SHA-256 |
|---|---:|---|
| `.gitignore` | 79 | `695cc83149b488048f6694958bbf7ac60fa3c598c867900049b58f297901c1bd` |
| `BK00_README.md` | 33,165 | `a22852bef5bec3fcb50fecf319e50860b19a047c8ddb72d2c6bfa866c4aec451` |
| `BK01_SharePoint.md` | 23,507 | `597dea323f4efcd0504330b05b6bebba7da23c2e9f38adbafd1ee05064f70c1b` |
| `BK02_Starter_Content.md` | 51,168 | `14e6ce3b6c6e04918d479ca0cefb347b686ba25c38226e0ea6ddbeab40024879` |
| `BK03_App.md` | 56,051 | `709cd1424cb0c1825416273b6e775b8bfb6ff7c3621a90ecb03c6c93191dfbd2` |
| `BK04_Flows.md` | 31,508 | `c60868fea0eaae400f410d283d8c8eff637ed95909ae70a0d97782b8e43a5535` |
| `BK05_PowerBI_Cockpit.md` | 29,088 | `3254804cf56f3b9451d61322c00d9c581e2ff65a8f6be00e586bcb5e44932b34` |
| `BK05_PowerBI_Theme.json` | 625 | `cb9f8776dfb108c08f5364fbbaeb0b3d591eaf4e44180f62f6bf638323877981` |
| `BK06_Touchless_Engine.md` | 10,987 | `a63035ab7b6e82fa404a4756e16f574c6558362529a667dde7cbab6e7030ce31` |
| `BK07_Test_Plan.md` | 14,256 | `f991eaea31e13d191637c7654bf33527f7f02580da3846b3f906b803fb47ac18` |
| `BK08_Rollout_to_Dataverse.md` | 7,751 | `5264aa9e10dff2332e5379689ce6269764fac5d0f9813625e8bbaf1eabb37ed2` |
| `BK09_Setup.md` | 14,547 | `7cfe6931970003343af63100c330a0a2efe70ccfe5d512d3d876cc6272310428` |
| `BK10_Code_Standard.md` | 13,135 | `990c9fe23d6814b991cf49c247975287ca6bb9c1c8c63e6343445ba7bf1db207` |
| `BK11_Handover.md` | 9,204 | `64d3c6132a74b41d92adc3609acbf465795ca7f2381fe9496bdca5d8999e4875` |
| `CHANGELOG.md` | 5,540 | `618785e29f2edc7d24b3bc210e5b804def759391a748801d8dba0e13c7c3ec13` |
| `control_tower/__init__.py` | 103 | `86449b26c7aecf52335ea8c373d086de0da27cc815c0a3cba88421b31b81a271` |
| `control_tower/errors.py` | 485 | `55f2877eeaf62922bd96fa1d5cf4340d0f1acc0f4ac131e6f44aebde47bae7ad` |
| `control_tower/kit/__init__.py` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `control_tower/kit/__main__.py` | 2,022 | `c093f7855ecd665f1dc02787b36a16e39c4b1a45e5d12786d1a50657c9120cb0` |
| `control_tower/kit/check.py` | 7,682 | `49dfa1098a83f8c566316b0688e37d23a3741000cacef106c23f932b28e48f40` |
| `control_tower/kit/gen.py` | 38,103 | `417a90b03f3dce82b9c42fecc12abdee1b68a3ab1c1b0456419e1055422a807a` |
| `control_tower/kit/model.py` | 37,994 | `4bb0d7f1bc9780fb270f8a426ab323d309d0585b6ce8eebb53fb2f71fb4a9d49` |
| `control_tower/kit/samples.py` | 3,195 | `6f6e4c2ce11698e87733576ec3ba42b82ec1a919111f40ee47e6fe7d804d1f5f` |
| `control_tower/kit/verify.py` | 2,569 | `b08cb1e9926af921d257c59285f6c29b253a2af7b7e7e27f3952c0f15ae9ba18` |
| `control_tower/setup/__init__.py` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `control_tower/setup/__main__.py` | 107 | `abed7cf9cfc51f22c6e43cb8d4a819cdeafbfad90a186f4035f1cbe10280a156` |
| `control_tower/setup/auth.py` | 9,911 | `d90816fc512aa1ec0b510fadcee01ce3caaef15d3e0ac6e4ac418302e6faaaf1` |
| `control_tower/setup/build.py` | 33,995 | `cd124f3629d5be38d5e74daed7dcc772722ff0365d46473087b18e934f7ac8e5` |
| `control_tower/setup/cli.py` | 12,311 | `247bc8bc270bf2ec437e3bb1f23e1d94a6cba5ba7200fb222c1d213f16d3ab0f` |
| `control_tower/setup/contract.py` | 9,692 | `57776831c556ab2af0b4817cd3957ce4f7835486ac978982956bfb07e8889bd4` |
| `control_tower/setup/log.py` | 2,587 | `24158b8b66dbbb5edd29c374495602fc6945924d0f6236cab225aae9401d9f0c` |
| `control_tower/setup/rest.py` | 6,491 | `36bad6e724d820f849171e0d7c6ae5cd451ce0631e53ff22accced0218d737ba` |
| `control_tower/textio.py` | 1,997 | `f05041e504c1733751d6653989ecff86b49b9aeae6dbde5203fc17deb90a1199` |
| `control_tower/touchless/__init__.py` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `control_tower/touchless/__main__.py` | 118 | `0cc70158ad6cf75e0d8f72b6a862004b59053ef724fd12eada5fc8ac6a04ffd8` |
| `control_tower/touchless/engine.py` | 23,489 | `97e962063eda58d56edd455c8095097022281e8524a3deec454e1d7c6c02d074` |
| `data/BK02_seed_Branches.csv` | 166 | `e1ac0f3a3354a966a8e702af06a41a1f32e1fb4419dd6d819bad7ec3f47745c0` |
| `data/BK02_seed_FAQ.csv` | 3,678 | `622d242af8aa554fb9da3273e163235396e1ce5cc5dbe21cfcfbf2ddb8e8818c` |
| `data/BK02_seed_Milestones.csv` | 294 | `e11f9cf034995382e234f4c057c291c21bbec04bfdfad4fb1ee41041aa09c85e` |
| `data/BK02_seed_ReasonCodes.csv` | 1,062 | `04be25c731419dfb5ad450a54d434969f52f2e4b24c9414481e2c8adb1d8e2e6` |
| `data/BK02_seed_RoleHolders_template.csv` | 704 | `2b8413922a43951586324c71349f601d24ca6e3522d0ee016aca507f7a23f2ef` |
| `data/BK02_seed_Roles.csv` | 1,430 | `39e89cf78c6a5d13e27264b1509d8046d174f726f8dc99ad85875ed2c2b624c3` |
| `data/BK02_seed_Tasks.csv` | 12,154 | `96cf233f1a67efad68317c43af961acf1e39341ab0374dc7e2dbe73b77641b7e` |
| `data/BK06_SAMPLE_cw1_events_2026-W49.csv` | 4,800 | `793fad59b43a0fbf6a439b7029e903d56d883fe0d4120a3a35fa8d70ccac37a6` |
| `data/BK06_SAMPLE_cw1_jobs_2026-W49.csv` | 559 | `bd7bfcd66ab2e7996256648e525b04f4acaa0eac691e3dd635bc2956aa9c5da4` |
| `data/BK06_touchless_config.json` | 523 | `472b39ba4ca22fcec90673d33a62bcfc76935a0481a6b13e97a03d0a433928df` |
| `data/BK09_contract.json` | 25,772 | `20af2c4227335b1a034795e78c77efd5280b81c6b0d833e54d1cdd6568ad565e` |
| `pyproject.toml` | 865 | `f77d2650dba999dd813907888115355ebebd57673dfeed2a6b7b2ff3de5f9ea7` |
| `tests/conftest.py` | 165 | `1a6fcf204debff1d321823ec309f2776a9dd32c682ce896be4ee4ff3df5b73bd` |
| `tests/fake_sharepoint.py` | 34,875 | `fee31eddd21c828d5245509cde4c16f461ea4da436572566e9f3f9f9cceac735` |
| `tests/test_engine.py` | 16,659 | `b06fb6267a9ada86fc3bb9ee3d63f08f8ffc077cc7d4e8d6834455cb59038226` |
| `tests/test_kit.py` | 3,284 | `6e7f9e7aea1c9e119178d892e93f9e54c69164d32da49119062bb32cd7c38b17` |
| `tests/test_setup.py` | 27,616 | `4215161ccd318f01eb05c2dbd57d7367867eb5c0d59ac002cfe667a1f0091365` |

One file by hand, on Windows: `certutil -hashfile FILE SHA256`. On macOS or Linux: `shasum -a 256 FILE`.
