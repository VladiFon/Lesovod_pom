# Контрольные точки перед стабилизацией
Снимок на начало этапов 2–4. Это идентификаторы Git и списки изменений, без содержимого файлов. После обновления PR №70 его исходная вершина остаётся в истории. Сокращённые номера PR относятся к репозиторию своего раздела.

## Как проверить и восстановить
1. В изолированной среде получить историю соответствующего репозитория. Не переключать рабочий сервер. Скопировать полный идентификатор нужного коммита из таблицы.
2. Выполнить `git rev-parse <коммит>^{tree}` и сравнить с деревом раздела для основной точки. Для любой ветки проверить наличие коммита через `git cat-file -e <коммит>^{commit}`.
3. В закрытом временном каталоге создать копию через `git worktree add --detach <новый-каталог> <коммит>`. Проверить `git status --porcelain` и `git rev-parse HEAD`. Не публиковать содержимое. Сборки Android изолировать от действующей подписи.
4. До обновления отдельно проверить возврат базы, документов, загрузок и настроек. Контрольная точка Git не содержит резервную копию данных предприятия. Идентификаторы требуют сохранности объектов Git.
В столбце «Сверх базы» перечислены коммиты ветки, недостижимые из основной точки, включая общие с другими ветками. Это разница истории. Совпадение функциональности проверяется отдельно. Для точной разницы используйте `git diff <база>...<коммит>` при наличии общего предка.

## Lesovod_pom
База [claude/blissful-davinci-ifdpff](https://github.com/VladiFon/Lesovod_pom/commit/fcf66ba0ed7f72a2a5ad140bb844da38aace9cfd) · `fcf66ba0ed7f72a2a5ad140bb844da38aace9cfd`

Дерево `bd8fcd8f227183c21197e2d1d44cff1fd36fdb7b`

| PR | Из ветки | В ветку | Состояние |
|---|---|---|---|
| [№70](https://github.com/VladiFon/Lesovod_pom/pull/70) | codex/project-docs | claude/blissful-davinci-ifdpff | Черновик |
| [№61](https://github.com/VladiFon/Lesovod_pom/pull/61) | feature/bot-management-ui | claude/blissful-davinci-ifdpff | Конфликт |
| [№56](https://github.com/VladiFon/Lesovod_pom/pull/56) | claude/project-thread-r34s0x | claude/project-thread-e7m10k | Открыт |
| [№55](https://github.com/VladiFon/Lesovod_pom/pull/55) | claude/project-thread-e7m10k | claude/project-thread-0h3grn | Открыт |
| [№54](https://github.com/VladiFon/Lesovod_pom/pull/54) | claude/project-thread-0h3grn | claude/project-thread-jhi4wr | Открыт |
| [№53](https://github.com/VladiFon/Lesovod_pom/pull/53) | claude/project-thread-jhi4wr | claude/project-thread-07n60m | Открыт |
| [№52](https://github.com/VladiFon/Lesovod_pom/pull/52) | claude/project-thread-07n60m | claude/project-thread-c1hsce | Открыт |
| [№51](https://github.com/VladiFon/Lesovod_pom/pull/51) | claude/project-thread-c1hsce | claude/project-thread-z1vgrn | Открыт |
| [№49](https://github.com/VladiFon/Lesovod_pom/pull/49) | claude/project-thread-kam4jj | claude/project-thread-z1vgrn | Открыт |
| [№48](https://github.com/VladiFon/Lesovod_pom/pull/48) | claude/project-thread-z1vgrn | claude/blissful-davinci-ifdpff | Конфликт |

| Ветка | Коммит | Сверх базы |
|---|---|---|
| chore/phase1-repo-cleanup | `26f4274099117c763a5db60b1ab03ccf0ac64ac5` | — |
| chore/phase2-repo-cleanup | `4a4a1e28094dd625b86dcc73117ca3be799d3585` | — |
| claude/app-improvements-plan-qkvcog | `7042274a5a6a457a78deb696781b8b6138fe1646` | 7042274a5a, f693233f05, 49ab5a9632, d636dd2d00, 56116ffa60 |
| claude/blissful-davinci-ifdpff | `fcf66ba0ed7f72a2a5ad140bb844da38aace9cfd` | — |
| claude/forestry-reports-maps-vc6kr4 | `0a583672c325bdc0bfce3e209bb7a28da456e9ec` | 0a583672c3 |
| claude/nice-noether-jnmxfb | `6513bde4ecc5f9725b4e9684542454044453a081` | 6513bde4ec |
| claude/practical-cori-6o1wbk | `31174f1248f1ab20d1f62c96cb3915cf18169f88` | 31174f1248, 78e57f3a97 |
| claude/project-thread-07n60m | `0414167f3e09a523ae07cf6a8c4a57a5bc158bac` | 0414167f3e, 28554a0db0, 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-0h3grn | `6fc4c8598b3ae39e86b91deb45c358a60e26b2cf` | 6fc4c8598b, c09aa5544c, d4945057a2, dadbb31464, b31030ec90, 869b0714de, 7528e7dc30, 3ad2800b4b, f8503537ff, a65e67e989, 31f2646b38, 1f021827c7, 5656bba197, b4e059ed2c, ba6a131798, 919f7c5eec, 0414167f3e, 28554a0db0, 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-1oq2e6 | `936ced19f2f866aa982cb5857aac098df5ebb1d0` | — |
| claude/project-thread-2wmje3 | `958007177d11ce2a5dbcd8160374680acc9f0aee` | — |
| claude/project-thread-43lnrc | `f45a581e6e6a4be80cee6d023f115567e475a816` | — |
| claude/project-thread-43uguf | `5f907d09dbc628ced4b29ea2bbd877db43dda756` | 5f907d09db, 4535a6986a, 06e99452fa, 31ebdf515a, 463803331f, 0401ce4bfc, 5426e1817f, 60068c3f67, ad1c35e7bd, 737ba7ce4f, 5a55f09bd4, eed4afa17f, a75f6de454, eec03319d5, 6c9ec0c2bf |
| claude/project-thread-46pfbv | `0b2c6e4d5349e46ea9de7d46e82115629d702df3` | — |
| claude/project-thread-4jsmij | `116e3111c70a0b89032f1e9e3087698273ef051b` | — |
| claude/project-thread-5weqxh | `1ecd09927065f4f4ba512a2e831105d7cff90de8` | — |
| claude/project-thread-85wpok | `a5bafb9b5c331a662eaa9ef2f764da5237c32d82` | — |
| claude/project-thread-99cgxj | `742d721d61e6d5979e63f9c3ef7ebc9144fd7247` | — |
| claude/project-thread-a5hz34 | `20714ddc1fb5829db0cac4c4038acf7e8b143fe0` | — |
| claude/project-thread-apud3d | `6b47449960c6157965c9b6342255e179618c0e7c` | — |
| claude/project-thread-c1hsce | `57773eaf20b901381f3b49a533c76711f07b323f` | 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-cd39e1 | `851a364a66eb5404fedf278b7077e9484130dbcb` | — |
| claude/project-thread-e7m10k | `22529d10db64b8ffe2798482fe670e4a3f7e3917` | 22529d10db, 3e10f99051, 97c588acac, 6fc4c8598b, c09aa5544c, d4945057a2, dadbb31464, b31030ec90, 869b0714de, 7528e7dc30, 3ad2800b4b, f8503537ff, a65e67e989, 31f2646b38, 1f021827c7, 5656bba197, b4e059ed2c, ba6a131798, 919f7c5eec, 0414167f3e, 28554a0db0, 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-efd1in | `5191a0db45f57834b021f989917c6eca0b522c79` | — |
| claude/project-thread-hde3sf | `770c4165081853d7be4629d6f3a3f3892fef361c` | — |
| claude/project-thread-jhi4wr | `c09aa5544c53cce45fdab0921f4c74e8a68eaa3c` | c09aa5544c, d4945057a2, dadbb31464, b31030ec90, 869b0714de, 7528e7dc30, 3ad2800b4b, f8503537ff, a65e67e989, 31f2646b38, 1f021827c7, 5656bba197, b4e059ed2c, ba6a131798, 919f7c5eec, 0414167f3e, 28554a0db0, 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-k7iw0r | `27a4b6c2e7934d003e87ac91607a621f03f35bfc` | — |
| claude/project-thread-kam4jj | `9e1af8df46fa210f7b1308a825fa294a2af66313` | 9e1af8df46, cbf6d8abe9, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-kcn51r | `38896489075b067becb679ec76e831f8ff930681` | 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-ljwiy1 | `eba2f57a855fd2a56623b645b1f1a0ac92f2039d` | — |
| claude/project-thread-nte8dx | `f2eea616747ea838a641bbcffaa71957d9cca285` | — |
| claude/project-thread-o8aa4f | `54c4ab4637be66c2b5f0c7a83f72ab8a06cb327c` | — |
| claude/project-thread-qmhnvj | `6b9815bd7be6af1129f229c9081c76dd869a7ea0` | — |
| claude/project-thread-r34s0x | `60f7c01eb188a94d6538a60a2def39bf632e9376` | 60f7c01eb1, 22529d10db, 3e10f99051, 97c588acac, 6fc4c8598b, c09aa5544c, d4945057a2, dadbb31464, b31030ec90, 869b0714de, 7528e7dc30, 3ad2800b4b, f8503537ff, a65e67e989, 31f2646b38, 1f021827c7, 5656bba197, b4e059ed2c, ba6a131798, 919f7c5eec, 0414167f3e, 28554a0db0, 57773eaf20, 6d14f18d1d, fd43342c1f, 154bf6a384, a46d7a9f04, 1631ab4f8d, c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| claude/project-thread-rb74g0 | `ca2856a67bcbcd42c2dca5173341e3996df421b4` | — |
| claude/project-thread-ss3o8j | `a3a4515b180e96aab997f16bb98fda49da98e37d` | — |
| claude/project-thread-ubolgv | `faf7610a9b6699fd8a84a63c84508d209023bccf` | — |
| claude/project-thread-y2toch | `90359bb0b98f94a7eeca597c96297bac28974d22` | — |
| claude/project-thread-z1vgrn | `c17e0d36db633423c4b119cfa7cf7514c38ed3ac` | c17e0d36db, 3889648907, a946313606, 9330998f2a, 5ed23d1f83, 4c72cbf0b8, fd0b46794d |
| codex/project-docs | `11b8d20c246f9471cb2ee41b336fe988991b1c53` | 11b8d20c24 |
| feat/kniga-year-taxation-hoz-section | `facec926cf0dad5d9f6a4ef04c50e0391ce1caef` | — |
| feat/perechet-vedomost-mdo | `65c5a44f559b3e0374793c29e8d2a1476464cdc4` | — |
| feature/bot-framework-phase5 | `2807d01deccbca69162ca6086b643a45a3551402` | 2807d01dec |
| feature/bot-management-ui | `bac247dc5530b58faf277e1cf30964612b338c93` | bac247dc55, ee2c502660, 91cd0e4d2c |
| feature/main-bots-proekty | `7d1525cda1c0a5df616a83def597a5e0514f353f` | 7d1525cda1 |
| feature/proekty-lk | `24a2de71bff858b6359883483074e379052ea169` | 24a2de71bf |
| feature/taxation-book-versions | `0aaceba73852e903b8c0a818750f7ad49d443afa` | 0aaceba738 |
| feature/taxation-versions | `79046203f039aa45480aa0075068c9ad1c7b65c8` | 79046203f0 |
| fix/perechet-download-auth | `20e4151fb0279b2cf5531b7d281a4e0007179c4c` | — |
| fix/perechet-template-text | `81f4d5dbcb72619f3939ca63a23f4e757054c644` | — |
| main | `8ee8ff7c6bfd2169e6e599da2aa8745978b05f47` | — |
| vernut-interfeis | `254cbbbd805f2df3a8b721b01a91b34ad354be22` | — |

## LesovodMobile
База [main](https://github.com/VladiFon/LesovodMobile/commit/91a5cf04227b8189082c0a762c5845a5e72fd0c4) · `91a5cf04227b8189082c0a762c5845a5e72fd0c4`

Дерево `70b45f50b3ca0acb93a50e7fe4b6ed501cfe2e3b`

| PR | Из ветки | В ветку | Состояние |
|---|---|---|---|
| [№48](https://github.com/VladiFon/LesovodMobile/pull/48) | chore/phase1-repo-cleanup | main | Открыт |

| Ветка | Коммит | Сверх базы |
|---|---|---|
| chore/phase1-repo-cleanup | `9448e52d1c311248c5c04ac250b0d7067cab7777` | 9448e52d1c |
| claude/forestry-reports-maps-vc6kr4 | `971db5790048dfe4e50e42eb6b8c78cc30169ff5` | 971db57900 |
| claude/hopeful-cori-q3z89y | `04381e4f4bd5391e0f1862ab371607859d56e050` | 04381e4f4b, 984a9a65da, f570b0977f, 576cb3968c, adfc6312b3, b5c6ccbfd4, 7af66b30be, 624cac7a79, 4ccf732a00, 30fe86264f, 5de39f161b, 452910d1f5, a4ba27a389, 4dce414902 |
| claude/inventarizatsiya-vvod | `bc0d42ecbc8d835939a6040d160c6dec5a2eb126` | — |
| claude/kind-wright-piy9xl | `53722bc7400e4e243ad1cb3c50f7f11e2ea1df9b` | 53722bc740 |
| claude/project-thread-1oq2e6 | `519f81aaf02bcca88054c91dd063a38ed6d50f21` | — |
| claude/project-thread-2wmje3 | `f64895d5086e2a15049f1dd7da3319cb05a1079a` | — |
| claude/project-thread-46pfbv | `962b09970fa5ba88260f464284af0876366bd027` | 962b09970f, 39829ee1b4, 21bc854cdf, 2ec00849e4, 5cd24b2365 |
| claude/project-thread-4ecu09 | `bdd6ebcf15ac03b2bd93d0733e99cf11a11e9693` | — |
| claude/project-thread-4jsmij | `29ee902670620063c1865194f096a132a501c12d` | — |
| claude/project-thread-85wpok | `2eb91b174b57acb3191dce69df10f6592d305f3a` | — |
| claude/project-thread-e7m10k | `0534c739044c87016064bd460764f6b2d06d6bba` | — |
| claude/project-thread-g264zk | `41c5bd903bbcb51c86c1fa25d0d3079f0f12a3cb` | — |
| claude/project-thread-hde3sf | `99e2d3837a716e1d9a64dc7cfe5b2959ac49edae` | — |
| claude/project-thread-jhi4wr | `abd24b037c9bbecd462df6f2408b697dcf4a29bd` | — |
| claude/project-thread-k7iw0r | `9f035906b9da19a3c88842b571770beab8d32b47` | — |
| claude/project-thread-kam4jj | `39added7d60d843ff467a0d909531612c7cebc77` | — |
| claude/project-thread-kcn51r | `1dac04124cc5b10e96a438162599078e80514479` | — |
| claude/project-thread-ng5zbs | `6c1aa56d3d480c06a16be5a53cb1166adb96b215` | — |
| claude/project-thread-nte8dx | `604b58db9b306666a1193e32e1cfd43e439540a5` | — |
| claude/project-thread-o8aa4f | `d33bb36ed1cac1922b72cd19af5f8347615ca4a4` | — |
| claude/project-thread-qmhnvj | `b2607663fedb8bfdb1b399a4eeeb833e75dbb642` | b2607663fe |
| claude/project-thread-ss3o8j | `4efc78aa5eb148b98036642a5e02d4a7ce2857b8` | — |
| claude/project-thread-ubolgv | `f6b6f55814f5f18610f8735ea16d29f281cf8001` | — |
| claude/project-thread-wnx3f0 | `fa9bf3114ad999ecb9d6719365bb882a38fc2a30` | — |
| claude/project-thread-y2toch | `a05a394fc736857c7380fe440e6459e28f6e4dff` | — |
| fix/tabel-mesto-raboty | `11d33479a7b34b2c9345950711bdd984e3cabe35` | 11d33479a7 |
| main | `91a5cf04227b8189082c0a762c5845a5e72fd0c4` | — |

### Метки выпусков

| Метка | Коммит |
|---|---|
| kubaturnik-v1.0.0 | `93f54466aad2d818c7eed969f23c12c3fac7287d` |
| kubaturnik-v1.1.0 | `07cc711b8862e5351dde24274fe364603709d315` |
| v0.10.0 | `b3d8d8d7846f081aebac1d9bf19d849af1b8069f` |
| v0.10.1 | `e3050c062e7ea60ea37a36df173e96c41f61ed63` |
| v0.11.0 | `f5e71209493b9dd0ef1d35e861bedd29ff8b41af` |
| v0.11.1 | `01c6b834b3d38f171af33a45f60d1f6c84626d4d` |
| v0.11.2 | `d39491eff55e60837959cb991b16172eba80ec30` |
| v0.12.0 | `35311ad5052f77b6a97b67b717c9c25545a3de3a` |
| v0.13.0 | `15255ce7fc1f810d28c71f511ae30f0a97939aff` |
| v0.14.0 | `870fc54300cb0a1dee3ac522e592636cdfce620c` |
| v0.15.0 | `7f2bcc888cd19b9a13edbcee98f241179b83d10c` |
| v0.16.0 | `270fb883d547ebda897c300f72a343c1be0f1b58` |
| v0.17.0 | `1768ca57bd50c3baa28030205e35a029bd68a9d1` |
| v0.18.0 | `7e0c141a0296bf105f87777d7b7ed24fd82d15e0` |
| v0.19.0 | `23df2984e8071a8363abc39196d6605cea603d5a` |
| v0.2.0 | `a82ef91deb6d5ad69e98c5d31e02f57ef60647b4` |
| v0.2.1 | `50c611c9d283706f4f96fb7f41e4f0fee1679155` |
| v0.20.0 | `174d746dde3eeaffac579bcf1861bc5eac78686b` |
| v0.21.0 | `bdae10e6fdac303335b92bf0b2feed903960db22` |
| v0.21.1 | `91a5cf04227b8189082c0a762c5845a5e72fd0c4` |
| v0.3.0 | `2f695cd548faecb29ac2aa1f5759b87fa7b5355f` |
| v0.4.1 | `99e2d3837a716e1d9a64dc7cfe5b2959ac49edae` |
| v0.4.2 | `e0112937651177aa6b4fb75bae2aa74d8abe66d4` |
| v0.5.0 | `2abc244a574833a2b3b1f679bac275f3376aca24` |
| v0.5.1 | `1b151a06149cb7450a43714fcef46bf46ec81f17` |
| v0.5.3 | `b00a0dbf3a3c3fc96647cac34d6e3998da2b8475` |
| v0.6.0 | `17ff3601864bfa0a9077c3d66b1ebe365401458c` |
| v0.7.0 | `05d47c7bae0c2675f1b8e866335a8d076ad75d93` |
| v0.7.1 | `c45b3b239199e3c1cf5e80fe155efa5114615cf3` |
| v0.8.0 | `cc1bd8ef8e6c584e5813f28481168adad6794451` |
| v0.8.1 | `9e66fb10fbc4e342147fa8a2827626fdc86e7d83` |
| v0.8.2 | `15abbde62c079bd821b59451e48937c9c84e222d` |
| v0.8.3 | `bbbecfea1b4249879fc5bce60e4fb15be9521db2` |
| v0.9.0 | `8f69782a4454d7881ead3c67e05175a22f728344` |
| v0.9.1 | `3facfe2a5968cf1accc3691af888a021f11ed686` |
| v0.9.2 | `a9bc39963ae231d3c04e618f892798ab4716eb6e` |
| v0.9.4 | `801803b96cc83db76f91c72f3b320c989d4eaf93` |

## Qgisconnectlesovodmodul
База [main](https://github.com/VladiFon/Qgisconnectlesovodmodul/commit/7076c16982c016c26f41b863cabdbc7d457d5596) · `7076c16982c016c26f41b863cabdbc7d457d5596`

Дерево `c2bb89cfee8dcc5053db8211c24ba4830358c960`

| PR | Из ветки | В ветку | Состояние |
|---|---|---|---|
| [№14](https://github.com/VladiFon/Qgisconnectlesovodmodul/pull/14) | claude/project-thread-jhi4wr | main | Конфликт |

| Ветка | Коммит | Сверх базы |
|---|---|---|
| chore/phase1-repo-cleanup | `15da81950ff5ad9f19dd292e716289ca2aecb95f` | — |
| claude/forestry-reports-maps-vc6kr4 | `7b7298987d2bb8bbc0cc1603b0f993d6450d6d52` | 7b7298987d |
| claude/intelligent-hamilton-kfisa8 | `b571c30d1b26aa4855e7120828da70c9bec9b34c` | b571c30d1b, 91909e156b, 8175b65de7, 665dfb8584 |
| claude/project-thread-1oq2e6 | `50eeeb60f8fc617e2bc9a22bd8b2c4e743449f41` | — |
| claude/project-thread-5tamu7 | `9413ab50026a71a71e933fb143a975b736d4d4bb` | — |
| claude/project-thread-9p2atd | `0cdeafb95374131a9b27454995fdca32ffd6c296` | — |
| claude/project-thread-a5hz34 | `90d682f5beb24d2cc47792f2703dfa9ed76e4eca` | — |
| claude/project-thread-apud3d | `f617bb09698cde37fcda913aafa2ac840b5db61a` | — |
| claude/project-thread-cd39e1 | `4cfbd07e8f26f2b80502e9857fe3f4236eb3aefa` | — |
| claude/project-thread-e7m10k | `fce02d3a259edcfcdc3daf344daefc298558520b` | fce02d3a25, 3db7b03a8c, e2241421f1, 4a02aac7d7, ff0e363395 |
| claude/project-thread-hde3sf | `9c5f7f800f8aacdcaa81b5b8b6ded0ae6ebc5b0f` | — |
| claude/project-thread-jhi4wr | `05e1bed98aceb7db7108c4151041bbb23cb7f846` | 05e1bed98a, 117ee688c6, 3934c0425d, 356db156a5, fce02d3a25, 3db7b03a8c, e2241421f1, 4a02aac7d7, ff0e363395 |
| claude/project-thread-k7iw0r | `0cf5c668da686a4464792a5790546dcfed8e4b64` | — |
| claude/project-thread-ss3o8j | `560075cc69f12377c720ae59829d9530ecd0f039` | — |
| claude/project-thread-y2toch | `8ce953a3ce8cfab0f6f09e748ed0c7abae2d7674` | — |
| lokalno-arhiv-0.15.0 | `49002739d1ea2411a9b85c1908c80f70590aa0f7` | — |
| main | `7076c16982c016c26f41b863cabdbc7d457d5596` | — |
| vydel-celikom-0.14.0 | `3934c0425d6fbfb84f0373bddce449ed79e57c0c` | 3934c0425d, 356db156a5, fce02d3a25, 3db7b03a8c, e2241421f1, 4a02aac7d7, ff0e363395 |
