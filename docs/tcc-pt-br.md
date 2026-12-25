# Guardian Device: proteção pós-quântica para marca-passos já implantados

*Estudo em formato de TCC, versão final. Autoria: Alexys. Versão de 25/12/2026: o estudo está encerrado, com foco na criptografia. O capítulo 9 resume o que fizemos, a resposta e o que ficou de fora.*

> **English version (main):** [README](../README.md). Documentação técnica do código (em inglês): [TECHNICAL.md](TECHNICAL.md).

## Sumário

- [Glossário](#glossário)
- [1. Introdução](#1-introdução)
- [2. O problema](#2-o-problema)
- [3. Metodologia](#3-metodologia)
- [4. Hipóteses](#4-hipóteses)
- [5. Proposta: Guardian Device](#5-proposta-guardian-device)
- [6. Modelo de ameaças do Guardian: e se atacarem o próprio guardião?](#6-modelo-de-ameaças-do-guardian-e-se-atacarem-o-próprio-guardião)
- [7. Resultados do simulador](#7-resultados-do-simulador)
- [8. Limitações](#8-limitações)
- [9. Conclusão: o que fizemos e o que ficou de fora](#9-conclusão-o-que-fizemos-e-o-que-ficou-de-fora)
- [10. Referências](#10-referências)
- [Aviso](#aviso)

# Glossário

*Os termos técnicos do estudo, explicados para quem não é da área. Cada termo também é explicado na primeira vez que aparece no texto.*

## Criptografia

- **Criptografia:** técnicas para embaralhar uma mensagem de modo que só quem tem a chave certa consiga ler.
- **Chave:** um número secreto, bem grande, usado para embaralhar e desembaralhar mensagens.
- **Cifrar / cifrado:** embaralhar com uma chave. Um pacote cifrado parece lixo para quem não tem a chave.
- **Criptografia de chave pública:** cada aparelho tem um par de chaves. A **chave pública** pode ser mostrada para todo mundo, e a **chave privada** fica escondida. Serve para dois aparelhos que nunca se viram combinarem um segredo, mesmo conversando em público.
- **ECDH P-256:** o método de chave pública que o Bluetooth usa para dois aparelhos combinarem um segredo. "ECDH" é o nome da técnica (baseada em curvas elípticas) e "P-256" é o tamanho da curva usada. É seguro contra os computadores de hoje, mas não contra um computador quântico grande.
- **AES-128:** o método que embaralha os dados depois que os aparelhos já combinaram a chave. Ele continua seguro mesmo contra computadores quânticos.
- **LTK (chave de longo prazo):** a chave que sai do pareamento Bluetooth e fica guardada. O implante usa a mesma LTK por anos, em todas as conversas.
- **Chave de sessão:** uma chave nova, criada a partir da LTK a cada conexão.
- **Nonce:** um número usado uma única vez, para que duas mensagens iguais nunca fiquem iguais depois de cifradas.
- **Selo de integridade:** uma marca presa à mensagem que mostra se alguém mexeu nela no caminho.
- **Criptografia pós-quântica:** métodos novos, feitos para resistir a computadores quânticos.
- **ML-KEM (ou ML-KEM-768):** o método pós-quântico escolhido pelo governo americano para dois aparelhos combinarem uma chave. Faz o mesmo papel do ECDH, mas um computador quântico não consegue quebrar. "768" é o nível de segurança. É o que o Guardian usa para falar com o hospital.
- **ML-DSA:** o método pós-quântico para **assinatura digital**, uma prova de que um arquivo veio mesmo de quem diz ter mandado. O Guardian usa para conferir se uma atualização do seu programa é verdadeira.
- **FIPS 203 / FIPS 204:** os documentos oficiais do governo americano que padronizam o ML-KEM e o ML-DSA.
- **TLS:** a criptografia que protege sites e apps na internet (o cadeado do navegador). A versão comum de hoje também usa métodos que um computador quântico quebraria.

## Computação quântica

- **Computador quântico:** um tipo diferente de computador, que usa efeitos da física quântica. Ainda não existe um grande o bastante para quebrar criptografia.
- **Qubit:** a unidade de informação de um computador quântico, como o bit nos computadores comuns. Quanto mais qubits, mais poderoso.
- **Algoritmo de Shor:** a receita que um computador quântico grande usaria para descobrir a chave privada a partir da chave pública. É ele que quebra o ECDH.
- **"Colher agora, decifrar depois":** gravar hoje conversas cifradas e guardá-las, esperando o dia em que um computador quântico consiga abri-las.
- **Oráculo (no simulador):** como o computador quântico ainda não existe, o simulador usa uma peça que "finge" ser ele: recebe uma chave pública ECDH gravada e devolve a chave privada. Contra ML-KEM, o oráculo nunca funciona.

## Bluetooth e rádio

- **Canal:** uma faixa estreita de frequência, como uma estação de rádio. O Bluetooth de baixa energia tem 40: 37 para dados e 3 para começar conexões.
- **Pulo de canal:** a troca de canal que o Bluetooth faz a cada poucos milésimos de segundo, seguindo uma regra pública.
- **Bluetooth / BLE:** BLE quer dizer *Bluetooth Low Energy*, o Bluetooth de baixo consumo usado por relógios, fones e implantes modernos.
- **Pareamento:** o primeiro encontro de dois aparelhos Bluetooth, quando eles se apresentam e combinam a chave (a LTK).
- **Secure Connections:** o modo de pareamento Bluetooth mais seguro hoje, que usa ECDH P-256.
- **Pacote:** um pedacinho de mensagem enviado pelo rádio. Uma conversa é feita de vários pacotes.
- **Telemetria:** os dados que o implante manda sobre ele mesmo e sobre o coração (bateria, batimento, estimulação, episódios de arritmia).
- **MICS:** uma faixa de rádio (402 a 405 MHz) reservada para implantes médicos. Muitos marca-passos usam essa faixa em vez de Bluetooth.
- **Escudo de rádio (jamming):** fazer ruído de rádio de propósito para atrapalhar quem está tentando gravar. No estudo, o Guardian faz esse ruído só durante as próprias conversas com o implante.
- **Espião:** quem grava as conversas pelo ar, com uma antena e um receptor.
- **dB (decibel):** uma forma de comparar intensidades. Cada 10 dB a mais quer dizer 10 vezes mais forte. 20 dB é 100 vezes, 30 dB é 1.000 vezes.
- **dBm:** a potência de um rádio medida em dB. 0 dBm é 1 miliwatt (a potência típica de um Bluetooth comum), 10 dBm é 10 vezes isso, −10 dBm é 10 vezes menos.
- **Margem de sinal (SINR):** quanto o sinal que interessa está mais forte que o ruído que chega junto. O espião precisa de uns 10 dB de margem para entender um pacote.
- **Perda no corpo:** quanto o sinal do implante enfraquece ao sair de dentro do peito.
- **Desvanecimento:** variações naturais na força de um sinal de rádio, porque ele bate em paredes, pessoas e móveis.
- **MIMO:** um receptor com várias antenas, que consegue separar sinais vindos de direções diferentes e, com isso, tirar parte do ruído do escudo.
- **Cancelar o próprio ruído (full-duplex):** a capacidade de um aparelho ouvir enquanto ele mesmo transmite. O Guardian precisaria disso para fazer o escudo e ouvir o implante ao mesmo tempo.

## Aparelhos e programas

- **Firmware:** o programa que roda dentro de um chip. Em teoria pode ser atualizado.
- **Hardware:** a parte física, o circuito do chip. O que está gravado no hardware não muda depois de fabricado.
- **KB (kilobyte):** medida de memória. 1 KB são cerca de mil bytes; um byte guarda uma letra. A IA do paciente usa cerca de 3 KB.
- **Nuvem:** um computador de uma clínica ou empresa, acessado pela internet, em vez de um aparelho que o paciente tem consigo.
- **Guardian Device:** o aparelho externo proposto neste estudo, usado junto do corpo, que faz a ponte segura entre o implante e o hospital.
- **Somente leitura:** o Guardian só lê dados do implante e nunca manda comandos para ele.
- **Simulador (LatticeHeart):** o programa escrito para este estudo, que imita o implante, o Guardian, o celular, o hospital e os atacantes dentro do computador, sem rádio de verdade.
- **Dados sintéticos:** dados inventados pelo simulador, que imitam os reais mas não vêm de nenhum paciente.

## Ataques e defesa

- **Ataque passivo:** só escutar e gravar, sem mexer em nada. Não deixa rastro.
- **Ataque ativo:** tentar falar com o implante: parear um aparelho falso, mandar comandos, gastar a bateria.
- **Replay (repetição):** gravar uma mensagem verdadeira e mandá-la de novo depois, como se fosse nova.
- **Dreno de bateria:** fazer o implante gastar energia à toa, conectando nele muitas vezes.
- **Dreno discreto:** o mesmo ataque, mas feito devagar, logo abaixo dos limites das regras, para não ser notado.
- **Detecção de anomalias:** a IA que aprende o que é normal e avisa quando algo foge disso (seção 5.6, no [capítulo 5](#5-proposta-guardian-device)).
- **Mediana:** o valor do meio de uma lista. A IA usa a mediana como "o valor típico" de cada paciente.
- **Isolation Forest (floresta de isolamento):** um tipo de IA que separa o que é estranho do que é comum. No estudo, foi a IA "global", treinada com muitos pacientes.
- **MedMon:** um monitor de segurança para implantes proposto em 2013 por pesquisadores de Princeton, que usa regras fixas. Serviu de comparação para a nossa IA.
- **Alarme falso:** quando o sistema avisa de um ataque que não existiu.

## Órgãos e documentos

- **NIST:** o instituto de padrões dos Estados Unidos, que escolhe os métodos de criptografia oficiais.
- **NIST IR 8547:** o documento do NIST que marca o fim do ECDH: desaconselhado a partir de 2031 e proibido depois de 2035.
- **CNSA 2.0:** o cronograma da agência de segurança americana (NSA) para trocar a criptografia atual pela pós-quântica.
- **CISA / ICSMA:** a agência americana de segurança digital e os seus alertas sobre falhas em aparelhos médicos.
- **SweynTooth:** um conjunto de falhas descobertas em 2020 em chips Bluetooth de vários fabricantes, que afetou alguns implantes.
- **Anatel:** a agência que regula o uso do rádio no Brasil. Ela proíbe bloqueadores de sinal, com exceções só para órgãos públicos.

# 1. Introdução

## 1.1 Contexto

Os marca-passos e desfibriladores implantáveis mais modernos conversam por **Bluetooth Low Energy (BLE)**, o Bluetooth de baixo consumo, com o celular do paciente e com o tablet da clínica. Isso trouxe conforto: o paciente não precisa mais de uma caixa ao lado da cama, e o médico recebe os dados do coração a distância. Mas a mudança também trouxe para dentro do corpo um tipo de criptografia que a engenharia desses aparelhos sempre tinha evitado: a criptografia de **chave pública**. Nela, cada aparelho tem uma chave que pode ser mostrada para todo mundo (a pública) e outra que fica escondida (a privada), e é assim que dois aparelhos que nunca se viram combinam um segredo. No Bluetooth, o método usado é o **ECDH P-256**, na hora do **pareamento**, o primeiro encontro entre o implante e o celular.

O ECDH é seguro contra os computadores de hoje. Contra um **computador quântico** grande, ele não é. Um computador quântico é um tipo diferente de computador, baseado na física quântica, e com uma receita matemática chamada **algoritmo de Shor** ele conseguiria descobrir a chave escondida a partir da chave pública. Essa máquina ainda não existe, mas as estimativas de quando ela pode chegar ficaram mais curtas nos últimos anos, e o governo americano já marcou o fim do ECDH: desaconselhado a partir de 2031 e proibido depois de 2035 (NIST IR 8547, documento do instituto de padrões dos Estados Unidos).

## 1.2 Por que isso importa agora

Um marca-passo fica de 10 a 15 anos no corpo. Um aparelho implantado hoje ainda estará funcionando quando o computador quântico pode chegar. E existe um ataque que já começa hoje: **"colher agora, decifrar depois"**. Alguém grava a conversa Bluetooth pelo ar agora, guarda, e decifra anos depois, quando tiver acesso a um computador quântico. Como o implante usa a mesma chave por anos, uma única gravação do pareamento pode abrir anos de dados do coração.

Implantes novos podem um dia sair de fábrica com **criptografia pós-quântica**, ou seja, com métodos novos feitos para resistir ao computador quântico. O problema são os pacientes que **já têm** o implante, ou que vão receber um nos próximos anos. Para eles, trocar o aparelho antes da hora significaria uma cirurgia sem necessidade médica.

## 1.3 Objetivo

**Objetivo geral:** propor e testar o **Guardian Device**, um aparelho externo que protege os pacientes que já têm um implante com Bluetooth, até a troca do gerador por um modelo com criptografia pós-quântica.

**Objetivos específicos:**

1. Identificar o elo fraco da criptografia desses implantes contra um computador quântico.
2. Levantar o que se sabe, e o que não se sabe, sobre como os fabricantes implementam essa criptografia.
3. Projetar o Guardian e seu modelo de ameaças, incluindo os ataques contra o próprio Guardian.
4. Testar a proposta num simulador, medindo o que ela protege e o que ela **não** protege.

## 1.4 Como o texto está organizado

- O **capítulo 2** explica o problema: onde está o elo fraco, como funciona o ataque "colher agora, decifrar depois", quem é afetado e qual é a pergunta de pesquisa.
- O **capítulo 3** descreve a metodologia: revisão da literatura, pesquisa em fontes públicas e o simulador LatticeHeart.
- O **capítulo 4** apresenta as hipóteses sobre onde roda a criptografia dentro do implante e de onde vem a janela de risco de 5 a 8 anos.
- O **capítulo 5** descreve a proposta: o que o Guardian faz, como funciona uma noite dele e onde entra a inteligência artificial.
- O **capítulo 6** é o modelo de ameaças: o que acontece se alguém atacar o próprio Guardian.
- O **capítulo 7** traz os resultados do simulador e a resposta à pergunta de pesquisa.
- O **capítulo 8** trata das limitações, e o **capítulo 9** conclui: resume o que fizemos, a resposta e o que ficou de fora do estudo.
- O **capítulo 10** lista as referências, e o **Aviso** final explica que este é um estudo acadêmico.

# 2. O problema

## 2.1 O elo fraco: o pareamento Bluetooth

Quando o implante e um leitor (o app do celular ou o tablet da clínica) se conectam pela primeira vez, eles fazem um **pareamento**. No modo usado hoje, chamado BLE Secure Connections (o modo mais seguro do Bluetooth atual), o pareamento tem três fases:

1. **Apresentação:** cada lado diz o que sabe fazer (mensagens Pairing Request e Pairing Response).
2. **Combinação da chave:** cada lado manda sua **chave pública** de 64 bytes e os dois calculam o mesmo segredo com **ECDH P-256**. Dessa conta sai a chave de longo prazo (**LTK**, do inglês *Long Term Key*), que fica guardada nos dois aparelhos.
3. **Distribuição:** com a LTK, o resto da conversa já vai cifrado (embaralhado, só legível com a chave).

Depois do pareamento, cada conexão usa a LTK para criar uma chave de sessão, e os dados vão cifrados com **AES-128**, o método que embaralha os dados em si.

O ponto fraco está na fase 2. As duas chaves públicas viajam **abertas** pelo ar, e o algoritmo de Shor, num computador quântico, consegue recuperar a chave privada a partir de uma chave pública. Com ela, o atacante refaz a conta do ECDH, chega à mesma LTK e decifra tudo. O **AES-128 continua seguro**: o algoritmo de Grover, o melhor ataque quântico conhecido contra ele, só reduz a força pela metade, o que ainda deixa uma margem grande. Ou seja, o problema não é a cifra dos dados, é o **jeito de combinar a chave**.

## 2.2 "Colher agora, decifrar depois"

O ataque não precisa esperar o computador quântico para começar:

1. **Hoje:** o espião fica perto do paciente com um rádio barato e grava o pareamento e as conexões seguintes.
2. **Guarda:** ele não entende nada ainda. Só armazena.
3. **Daqui a anos:** com acesso a um computador quântico, ele recupera a chave a partir da gravação antiga.
4. **Resultado:** lê tudo o que foi gravado com aquela chave.

O que torna isso grave nos implantes é que **a mesma LTK é usada por anos**. No simulador deste estudo, um pareamento seguido de uma leitura por noite durante 10 anos deixou **3.650 noites** expostas, e o atacante precisou quebrar **um único** pareamento (capítulo 7, Cenário C). Uma noite de **telemetria** (os dados que o implante manda sobre ele e sobre o coração) tem poucos bytes, mas revela bateria, ritmo cardíaco, porcentagem de estimulação e episódios de arritmia.

## 2.3 O relógio

- **Quando o computador quântico pode chegar:** a pesquisa anual com especialistas do Global Risk Institute (7ª edição, 2026) estima entre 28% e 49% de chance de existir, em até 10 anos, um computador quântico capaz de quebrar a criptografia atual. Estimativas recentes de quantos **qubits** (a unidade de informação de um computador quântico, como o bit dos computadores comuns) seriam necessários para quebrar uma curva elíptica de 256 bits também caíram bastante (ver capítulo 4).
- **Prazo oficial:** o NIST IR 8547 (2026) desaconselha o ECDH a partir de 2031 e o proíbe depois de 2035.
- **Quanto dura um implante:** de 5 a 15 anos, conforme o modelo (Katz e Akiyama, 2007, e informações dos fabricantes).

Juntando essas três coisas, implantes colocados até o fim desta década ainda devem estar funcionando quando o risco ficar real. O capítulo 4 detalha essa conta e chega a uma janela de **5 a 8 anos**, que é o tempo que o Guardian precisa cobrir.

## 2.4 Quem é afetado

O problema existe só nos implantes que falam **Bluetooth** direto com o celular:

| Fabricante | Com Bluetooth (afetados) | Sem Bluetooth no implante |
|---|---|---|
| Medtronic | Marca-passos Azure, CRT-P Percepta, Serena e Solara, CDIs Cobalt e Crome (tecnologia BlueSync) | Linhas antigas |
| Abbott | Alguns CDIs e CRT-Ds (Gallant, Entrant) e monitores cardíacos implantáveis | Marca-passos como o Assurity, que usam radiofrequência e um aparelho de cabeceira |
| Boston Scientific | Só o monitor LUX-Dx | Marca-passos (Accolade, Proponent, Essentio), na banda MICS |
| Biotronik | Não confirmado | Implante fala com um aparelho de cabeceira, não com o celular |

Os implantes na banda **MICS** (402 a 405 MHz, uma faixa de rádio reservada para implantes médicos) usam protocolos próprios que, até onde se sabe, evitam a criptografia de chave pública por causa do consumo de energia. Eles têm outros problemas de segurança, mas não este. Este estudo trata só da geração com Bluetooth.

Há indícios públicos de que esses implantes usam a pilha Bluetooth **padrão** (o programa comum que faz o Bluetooth funcionar), e não algo próprio do fabricante: a Medtronic precisou avaliar e responder às falhas SweynTooth (2020), um conjunto de defeitos encontrados em chips Bluetooth de vários fabricantes, e informou que seu protocolo antigo (Conexus) não é usado nos aparelhos com Bluetooth.

## 2.5 A lacuna na pesquisa

Já foram propostos aparelhos externos para proteger implantes: o Cloaker (Denning, Fu e Kohno, 2008), o IMDGuard (Xu et al., 2011), o Amulet (Sorber et al., 2012), o escudo de rádio de Gollakota et al. (2011) e o MedMon (Zhang, Raghunathan e Jha, 2013), um monitor que vigia o rádio do implante e avisa quando vê algo estranho. Nenhum deles foi pensado para o computador quântico. Do outro lado, o chip pós-quântico para implantes apresentado pelo MIT em 2026 só serve para aparelhos **novos**. Ninguém tinha juntado as duas coisas e perguntado se um guardião externo protege os implantes **que já estão no corpo**.

## 2.6 Pergunta de pesquisa

> **Dá para proteger quem já tem o implante usando um aparelho externo, ou o último trecho sem fio, entre o implante e o guardião, deixa isso impossível?**

As duas respostas seriam úteis. Um "sim, com condições" dá um projeto de referência. Um "não" mostra um limite e justifica uma política de troca antecipada para essa classe de aparelhos. A resposta encontrada no simulador está no capítulo 7.

# 3. Metodologia

O estudo combina pesquisa em fontes públicas com testes num simulador. Como os fabricantes não publicam como seus implantes funcionam por dentro, o simulador é a forma de testar a proposta de modo justo e repetível.

## 3.1 Revisão da literatura

Juntamos três linhas de pesquisa que nunca tinham sido cruzadas:

1. **Guardiões externos para implantes** (2008 a 2013): Cloaker, IMDGuard, Amulet, o escudo de Gollakota e colegas e o MedMon.
2. **O estado real da criptografia em marca-passos:** artigos de análise de segurança, boletins dos fabricantes e alertas do governo americano.
3. **Criptografia pós-quântica:** os padrões do NIST, o instituto de padrões dos Estados Unidos. São o **ML-KEM**, que faz o mesmo papel do ECDH (combinar uma chave) mas resiste ao computador quântico, e o **ML-DSA**, que serve para assinar arquivos e provar quem os mandou. Também vimos os prazos para abandonar o ECDH.

## 3.2 Pesquisa de fontes públicas

Boletins de segurança dos fabricantes (Medtronic, Abbott), alertas da CISA (a agência americana de segurança digital, nos alertas ICSMA, sobre aparelhos médicos), patentes, artigos acadêmicos e documentos oficiais de prazos (NIST IR 8547 e CNSA 2.0, o cronograma da agência de segurança americana para a troca de criptografia). Cada hipótese do capítulo 4 se apoia em pelo menos uma dessas fontes.

## 3.3 O simulador LatticeHeart

O simulador foi escrito em Python e testa a proposta em sete cenários e seis ataques:

| Parte | O que faz |
|---|---|
| Protocolo | Pareamento BLE Secure Connections (ECDH P-256) e conexões cifradas depois, com a ordem, o tamanho e o estado (aberto ou cifrado) reais de cada mensagem |
| Aparelhos | Implante, Guardian (somente leitura), celular (só carrega) e hospital, cada um com suas chaves e regras |
| Ar e escudo | O canal entrega tudo aos aparelhos e guarda, para o espião, só o que o escudo não bloqueou |
| Atacante quântico | Como o computador quântico ainda não existe, um "oráculo" finge ser ele: recebe uma chave pública ECDH gravada e devolve a chave secreta. Nunca funciona contra ML-KEM |
| Paciente sintético | Bateria, batimento, estimulação, impedância e episódios de arritmia, inventados |
| Ataques e detecção | Seis ataques ativos e passivos, um conjunto de dados rotulado e três detectores (regras, IA do paciente, IA global) |

Os cenários são:

- **A (hoje):** implante fala direto com o leitor por ECDH.
- **B (Guardian):** ECDH entre implante e Guardian, ML-KEM entre Guardian e hospital.
- **C (anos com a mesma chave):** um pareamento e uma leitura por noite durante 10 anos.
- **D (Guardian com escudo):** escudo ligado em toda troca, com várias forças de escudo.
- **E (onde o espião está):** o Cenário D com três modelos de espião.
- **F (física de rádio):** o escudo com distância, potência, perda de sinal no corpo, variações naturais do sinal e um espião com várias antenas (MIMO), no lugar da efetividade suposta.
- **G (pulos de canal):** o Bluetooth troca de canal o tempo todo; quatro tipos de espião tentam acompanhar, com e sem escudo.

## 3.4 Medição

Para cada cenário medimos: quantos bytes passam em claro, se o atacante do futuro reconstrói a chave, quantas noites ele lê e quantos pacotes do hospital ele abre. Para os ataques ativos medimos se o ataque funciona e quantas vezes cada detector dá alarme, além do tamanho de cada modelo.

## 3.5 Avaliação

Os resultados são comparados com os prazos oficiais (NIST 2035, CNSA 2.0) e organizados numa tabela final de ameaça contra camada de proteção (capítulo 7).

## 3.6 Como lidamos com a falta de informação

Os fabricantes não publicam como o chip funciona por dentro, e é muito improvável que respondam se perguntarmos. Por isso, o foco do estudo é **formular as melhores perguntas e hipóteses possíveis**, sempre baseadas em fatos que existem e podem ser checados. No simulador, o que não sabemos virou **parâmetro**: a força do escudo, se o implante aceita pareamento de qualquer aparelho e se aparelhos pareados podem programar. Assim os resultados mostram o que acontece em cada caso, em vez de depender de um palpite. O estudo testa a proposta nas duas hipóteses do capítulo 4 (ver seção 7.8).

## 3.7 Ética

Nenhum teste foi feito em implantes reais ou em pessoas. Os ataques existem só dentro do simulador e aparecem no nível necessário para explicar as defesas (ver [Aviso](#aviso)).

# 4. Hipóteses

## 4.1 O que não sabemos (incerteza declarada)

Para saber se um marca-passo pode ganhar uma criptografia nova, precisamos saber **onde** a criptografia dele roda:

- **no hardware**, ou seja, gravada no próprio chip (não dá para mudar depois), ou
- **no firmware/software**, ou seja, num programa que roda no chip (em teoria dá para atualizar).

**Os fabricantes não divulgam isso, e não existe fonte pública que confirme.** Ninguém publicou a desmontagem de um marca-passo moderno mostrando o chip por dentro. As desmontagens públicas que existem são de aparelhos das décadas de 1970 e 1980.

Por isso, este estudo **trabalha com teoria**: em vez de afirmar uma resposta, ele levanta duas hipóteses e mostra que a proposta (o Guardian Device) faz sentido nas duas.

### O que as pistas indiretas mostram

Mesmo sem confirmação, existem pistas públicas:

- **Os chips Bluetooth comuns dividem o trabalho:** a parte que cifra os dados (AES) costuma ser um circuito pronto no chip, e a parte do aperto de mão (ECDH) costuma ser programa.
- **A Medtronic disse** que o Bluetooth dos seus implantes vem de "componentes de hardware prontos", e foi afetada pela SweynTooth (2020), uma falha no *software* da pilha Bluetooth de fabricantes de chip.
- **Uma patente da Medtronic** (US12088634) descreve a criptografia feita por um circuito que segue instruções guardadas na memória, ou seja, por programa.
- **Já houve atualizações de firmware em implantes** feitas na clínica para corrigir segurança: Abbott em 2017 e Medtronic em 2019 (em alguns modelos).

Essas pistas deixam a Hipótese A um pouco mais provável, mas **não provam nada**.

## 4.2 Hipótese A: AES no chip, aperto de mão no firmware

- O **AES** (que cifra os dados depois do pareamento) roda no **hardware** do chip Bluetooth. Ele continua seguro contra o computador quântico, então isso não é problema.
- O **aperto de mão (ECDH)**, que é a parte vulnerável, roda em **software/firmware**.
- **Consequência:** em teoria, daria para atualizar o firmware e trocar o ECDH por um algoritmo pós-quântico (como o ML-KEM, o substituto do ECDH escolhido pelo governo americano).

**Mas essa atualização tem custos que ninguém conhece:**

| Custo | Por que preocupa |
|---|---|
| **Bateria** | A bateria do implante não pode ser trocada sem cirurgia. Algoritmos pós-quânticos fazem mais contas e gastam mais energia. |
| **Memória** | As chaves pós-quânticas são bem maiores que as do ECDH. O implante pode não ter espaço. |
| **Processamento** | O processador do implante é feito para gastar pouquíssima energia. Pode ser lento demais para essas contas. |
| **Risco** | Atualizar um aparelho que não foi projetado para isso, dentro do corpo de alguém, pode dar errado. Um erro num marca-passo é um risco à vida. |

Um dado reforça a dúvida: em abril de 2026, o MIT apresentou um chip **dedicado** à criptografia pós-quântica para implantes, de 20 a 60 vezes mais eficiente que fazer o mesmo por software. Ou seja, até quem projeta do zero precisou de hardware especial.

## 4.3 Hipótese B: toda a criptografia no hardware

- A criptografia, incluindo o aperto de mão, está **gravada no hardware** do chip.
- **Consequência:** **não existe atualização possível.** O implante vai usar ECDH até o fim da vida dele, e só sai com a troca do aparelho.

## 4.4 O que vale nas duas hipóteses: o Guardian é temporário

Nas duas hipóteses, a conclusão é a mesma:

- **Na Hipótese B**, não há outra saída: sem atualização, só um aparelho externo pode proteger o paciente.
- **Na Hipótese A**, a atualização é possível em teoria, mas tem custo desconhecido e risco alto. Enquanto ninguém provar que é segura, o paciente continua exposto.

Por isso, o **Guardian Device é uma ponte, não uma solução definitiva.** Ele protege o paciente durante uma janela de **alguns anos (estimativa de 5 a 8 anos, explicada na seção 4.5)**, até que o implante seja trocado por um modelo novo, com hardware pós-quântico de fábrica.

```
Hoje                                  Daqui a 5 a 8 anos
 |                                              |
 |  Implante antigo (ECDH) + Guardian Device    |  Implante novo com
 |  protegendo o paciente                       |  hardware pós-quântico
 |----------------------------------------------|---------------------->
```

## 4.5 A janela de risco: de onde vêm os 5 a 8 anos

A estimativa junta duas informações: **quanto tempo um marca-passo fica no corpo** e **quando um computador quântico capaz de quebrar o ECDH deve existir**.

### Quanto tempo dura um marca-passo

- A bateria de um marca-passo dura, em geral, **de 5 a 15 anos**. Estudos citam de 7 a 12 anos para os de uma câmara e de 5 a 10 anos para os de duas câmaras (Katz e Akiyama, 2007). Fabricantes informam até 12 a 14 anos para modelos atuais.
- Quando a bateria acaba, o médico troca o **gerador** (a "caixinha" com bateria e chip), numa cirurgia simples. Nessa troca, o paciente pode receber um modelo mais novo. Ou seja, **a troca do gerador é a saída natural do problema**, e o Guardian só precisa cobrir o tempo até ela.

### Quando o computador quântico deve chegar

- **Pesquisa com especialistas (Global Risk Institute, 7ª edição, abril de 2026):** a chance de existir, em até 10 anos, um computador quântico que quebre a criptografia atual fica entre **28% e 49%**. Em até 15 anos, entre **51% e 70%**.
- **O custo está caindo rápido:** em março de 2026, o Google estimou que quebrar uma curva elíptica de 256 bits (o mesmo tamanho do ECDH P-256 do Bluetooth) precisaria de menos de **500 mil qubits físicos**, em poucos minutos. Outro estudo (Cain et al., 2026) fala em cerca de **10 mil qubits**, mas levando meses ou anos por chave. Nenhuma dessas máquinas existe ainda.
- **O próprio Google** se deu o prazo de **2029** para migrar seus sistemas para criptografia pós-quântica.
- **Prazo oficial do governo americano (NIST IR 8547, versão final de outubro de 2026):** o ECDH passa a ser **desaconselhado a partir de 2031** e **proibido depois de 31/12/2035**.

Por isso, o estudo usa **2030 a 2035** como o período em que o risco fica real.

### Quem vai ter acesso ao computador quântico

Mesmo quando existirem, essas máquinas **não vão estar livres para qualquer pessoa**, pelo menos no começo:

- Em **15 de dezembro de 2026**, os EUA passaram a exigir licença para exportar peças essenciais para construir computadores quânticos grandes (refrigeradores especiais, software de chips, lasers). O motivo declarado é justamente impedir que adversários quebrem criptografia.
- Vários outros países (como o Reino Unido) também restringiram a exportação de computadores quânticos.

**O que isso significa para o estudo:** no começo, quem tiver um computador quântico capaz de quebrar ECDH provavelmente será **um governo** ou um grupo muito grande. Isso reduz o risco para o paciente comum nos primeiros anos, mas **não elimina**: o ataque "colher agora, decifrar depois" deixa um atacante gravar a conversa hoje e esperar o acesso ficar mais fácil. Por isso o Guardian (com o escudo de rádio) faz sentido **já agora**, e não só quando o computador quântico chegar.

### Juntando as duas coisas

Os implantes mais recentes, perto de 2030, talvez já saiam de fábrica com criptografia pós-quântica (isso é uma **suposição nossa**: o MIT apresentou em 2026 um chip pós-quântico para implantes, mas ainda é protótipo e nenhum fabricante anunciou um marca-passo assim). O problema está nos **implantes um pouco mais antigos**, colocados antes disso, que ainda vão funcionar por anos depois que o computador quântico chegar.

**Exemplo:**

| Implante colocado em | Bateria dura | Fica no corpo até | Se o computador quântico chegar em 2032, fica exposto por |
|---|---|---|---|
| 2024 | 12 anos | 2036 | 4 anos |
| 2026 | 12 anos | 2038 | 6 anos |
| 2028 | 12 anos | 2040 | 8 anos |

É daí que vem a janela de **5 a 8 anos**: o tempo que esses implantes ainda funcionam depois da chegada do computador quântico, até a troca do gerador. É nesse período que o Guardian é necessário.

*Observação: os números da tabela são um exemplo para explicar a lógica, não uma previsão.*

## 4.6 Por que trabalhamos com perguntas, e não com respostas dos fabricantes

É muito improvável que os fabricantes respondam onde roda a criptografia dos seus implantes. Essa é uma informação que eles costumam tratar como segredo comercial e de segurança.

Por isso, o foco do estudo é **fazer as melhores perguntas possíveis**, mesmo que a resposta fique em hipótese. Cada pergunta e cada hipótese se apoia em **fatos que existem e podem ser checados**: boletins de segurança dos fabricantes, alertas do governo, patentes, artigos científicos e prazos oficiais. Assim, mesmo sem a resposta final, o estudo mostra um caminho bem fundamentado.

## 4.7 Resumo

| | Hipótese A | Hipótese B |
|---|---|---|
| Onde está o AES | Hardware | Hardware |
| Onde está o aperto de mão (ECDH) | Firmware | Hardware |
| Dá para atualizar? | Em teoria sim, com custo e risco desconhecidos | Não |
| Papel do Guardian | Proteção enquanto a atualização não é provada segura | Única proteção possível |
| Até quando | Até a troca do implante (5 a 8 anos) | Até a troca do implante (5 a 8 anos) |

## Fontes deste capítulo

- Katz, D.; Akiyama, T. (2007). *Pacemaker Longevity: The World's Longest-Lasting VVI Pacemaker*. Annals of Noninvasive Electrocardiology, 12(3). https://pmc.ncbi.nlm.nih.gov/articles/PMC6931941
- Mosca, M.; Piani, M. (2026). *Quantum Threat Timeline Report*, 7ª edição. Global Risk Institute / evolutionQ. Resumo: https://yellow.com/news/bitcoin-quantum-break-risk-10-years
- Babbush, R.; Neven, H. (2026). *Safeguarding cryptocurrency by disclosing quantum vulnerabilities responsibly*. Google Research. https://research.google/blog/safeguarding-cryptocurrency-by-disclosing-quantum-vulnerabilities-responsibly/
- QuTech (2026). *What do new quantum resource estimates mean for encryption?* https://qutech.nl/2026/04/09/expert-commentary-what-do-new-quantum-resource-estimates-mean-for-encryption/
- NIST IR 8547 (final, 2026). Resumo: https://quantumcomputingreport.com/nist-releases-final-ir-8547-establishing-definitive-post-quantum-cryptography-transition-timeline-and-deprecation-schedules/
- The Quantum Insider (14/12/2026). *U.S. Restricts Exports of Critical Quantum Computing Technologies*. https://thequantuminsider.com/2026/12/14/u-s-restricts-exports-of-critical-quantum-computing-technologies/

# 5. Proposta: Guardian Device

## 5.1 O que é

O Guardian é um aparelho externo, usado pelo paciente, que fica entre o implante e o hospital. Ele não mexe no implante e não exige cirurgia. É **temporário**: uma ponte até a troca do implante por um modelo com criptografia pós-quântica dentro (capítulo 4, de 5 a 8 anos).

## 5.2 Como funciona: um tradutor seguro

| Trecho | Como o Guardian fala | Por quê |
|---|---|---|
| Implante ↔ Guardian | Bluetooth com ECDH P-256 | É o único jeito que o implante entende |
| Guardian → celular → hospital | ML-KEM-768 (padrão oficial FIPS 203): o substituto pós-quântico do ECDH | Resistente a computador quântico |
| Atualizações do Guardian | Assinadas com ML-DSA (padrão oficial FIPS 204): uma assinatura digital pós-quântica | Prova que o software veio de quem deveria |

O Guardian guarda a chave do implante (LTK). O celular só carrega pacotes selados que ele não consegue abrir. Essa decisão, e a alternativa descartada de deixar a chave no celular, estão explicadas no [capítulo 6](#6-modelo-de-ameaças-do-guardian-e-se-atacarem-o-próprio-guardião).

## 5.3 Uma noite do Guardian

1. **Escudo liga.** O Guardian começa a gerar ruído no canal em que o implante vai falar.
2. **Leitura.** O implante manda a telemetria da noite (bateria, ritmo, estimulação, episódios de arritmia). O Guardian recebe tudo, porque sabe o ruído que ele mesmo gera.
3. **Escudo desliga.** O escudo nunca fica ligado depois da troca.
4. **Selagem.** A leitura é selada com ML-KEM-768 para o hospital: fica num "envelope" que só a chave do hospital abre. No simulador, 12 bytes de leitura viram um pacote de 1.128 bytes.
5. **Entrega.** O celular carrega o pacote até o hospital, que abre e recebe exatamente o que o implante mediu.

O primeiro pareamento com o Guardian é feito **na clínica, com o escudo ligado**, para que a chave nova nunca tenha sido gravada por ninguém.

## 5.4 Regras de segurança

- **Somente leitura:** o Guardian nunca programa o implante nem repassa comandos. No simulador, qualquer tentativa é recusada, e um teste automático garante isso.
- **Falha segura:** se o Guardian for roubado, perder bateria ou for hackeado, o implante continua funcionando normalmente. O pior caso é voltar ao risco que o paciente já tem hoje.
- **Escudo com limites no hardware:** potência baixa, tempo curto, desligamento automático e modo clínica (detalhes no capítulo 6).

## 5.5 Onde entra a inteligência artificial

A IA **não** conserta a criptografia e **não** detecta quem só escuta. Ela é um vigia em duas camadas:

1. **Rádio:** quem está tentando falar com o implante (pareamentos, conexões, comandos estranhos).
2. **Estado do implante:** mudanças fora do normal daquele paciente na telemetria (bateria caindo rápido, ritmo alterado sem visita à clínica).

No simulador, a melhor opção foi uma IA pessoal pequena (96 bytes), que aprende o normal de cada paciente. Como ela funciona está explicado, sem termos técnicos, na seção 5.6. Ela empatou com regras simples nos ataques conhecidos e foi a única a pegar um ataque feito para escapar das regras (capítulo 7). Quando a IA vê algo, ela avisa o paciente e a clínica. Ela não impede o ataque, porque o Guardian não pode mudar as regras do implante.

## 5.6 A IA, explicada sem termos técnicos

### Que IA é essa?

Não é uma IA de conversar, como um chatbot. É uma IA bem pequena, do tipo que **aprende o que é normal** e avisa quando algo foge disso. O nome técnico é **detecção de anomalias**. Ela cabe num chip pequeno, porque guarda só 96 bytes, menos que uma mensagem de texto curta.

### O que ela olha?

Uma vez por dia, o Guardian anota 12 números sobre aquele dia:

- **No rádio:** quantas vezes alguém tentou se conectar ao implante, quantas tentativas de pareamento houve, quantos comandos chegaram, quantos aparelhos desconhecidos apareceram, quantas conexões falharam na criptografia e quantas foram recusadas.
- **No implante (pela leitura da noite):** quanto a bateria caiu, o batimento médio e o mínimo, a porcentagem de estimulação, se o ritmo programado mudou e a impedância do fio (um sinal de que o eletrodo está bem).

### Como ela aprende?

Nos primeiros **60 dias**, depois do pareamento na clínica, a IA só observa. Para cada um dos 12 números, ela guarda duas coisas: o **valor típico** daquela pessoa (a mediana, o valor do meio) e **quanto ele costuma variar** de um dia para outro. É por isso que ela é **pessoal**: o normal de um paciente de 80 anos não é o normal de um de 30.

### Como ela decide que algo está errado?

Todo dia, ela compara cada número com o normal da pessoa e pergunta: **"quantas vezes a variação de costume isso está longe do típico?"** Se algum número estiver **6 vezes** ou mais longe, ela dá o alarme e diz qual número foi.

Exemplo: um paciente costuma ter 3 tentativas de conexão por dia, variando umas 2 para mais ou para menos. Um dia aparecem 18. Isso está 7,5 vezes a variação de costume longe do típico, então ela avisa: "conexões fora do normal". Já 5 conexões (1 vez a variação) não disparam nada.

### Ela continua aprendendo?

**Não, e isso é de propósito.** Depois dos 60 dias, o que ela aprendeu fica **congelado**. Se ela continuasse aprendendo sozinha, um atacante paciente poderia ir "ensinando" a IA aos poucos, aumentando o ataque devagar até ela achar que aquilo é normal.

A única exceção é a **visita à clínica**. Quando o médico muda um ajuste, o batimento e a estimulação mudam de verdade. Por isso, nos 14 dias depois da visita, a IA ignora esses três números e depois reaprende o novo normal deles. Todo o resto continua congelado. No dia da visita ela fica em **modo clínica**: não dá alarme, porque mudanças ali são esperadas.

### O que ela faz quando vê algo?

Ela **avisa** o paciente (no celular) e a clínica. Ela **não bloqueia** o ataque, porque o Guardian não pode mandar nada para o implante (ele é somente leitura). Além de avisar, um alarme **liga o escudo de rádio sozinho** por um tempo curto (decidido em 22/12/2026). A exceção é a clínica: lá o Guardian fica em **modo clínica**, e a IA só avisa, para não atrapalhar o médico.

### O que ela não consegue fazer?

- **Não vê quem só escuta.** Um gravador silencioso não muda nenhum dos 12 números.
- **Não conserta a criptografia.** Ela só vigia.
- **Longe do Guardian, ela vê pouco.** Se o ataque acontece fora do alcance do rádio do Guardian, só sobra a leitura da noite.
- **Ela erra às vezes.** Com batimentos reais de voluntários (seção 7.7), ela deu cerca de 2 alarmes falsos por pessoa por ano, em dias em que o coração ficou bem diferente do normal sem nenhum ataque.

### Por que não uma IA maior?

Testamos também uma IA "global", treinada com os dias normais de muitos pacientes (o nome técnico é **Isolation Forest**, "floresta de isolamento"). Ela ficou **2.000 vezes maior**, pegou menos ataques e deu cerca de 8 alarmes falsos por paciente por ano. Também comparamos com **regras fixas** escritas à mão, como "20 ou mais conexões num dia é ataque". As regras empataram com a IA pessoal nos ataques conhecidos, mas não pegaram nada de um ataque feito para ficar logo abaixo do limite (o "dreno discreto"). A IA pessoal pegou 72,6% desse ataque, porque para aquela pessoa 16 conexões num dia já é estranho (capítulo 7).

**Em uma frase:** é uma IA pequena e pessoal que aprende o normal de cada paciente nos primeiros 60 dias, depois congela o que aprendeu e avisa quando algum número do dia fica muito longe desse normal.

## 5.7 Onde a IA roda: no Guardian, no celular ou na nuvem?

*Decidido em 23/12/2026: a IA roda no próprio Guardian.*

A IA dá as mesmas respostas em qualquer lugar onde rode, porque a conta é a mesma. O que muda é **quando** ela recebe os dados de cada dia, se o escudo consegue ser ligado a tempo e **onde** os dados de saúde do paciente vão parar. "Nuvem" quer dizer um computador da clínica ou de uma empresa, acessado pela internet.

### O caminho dos dados

- **Guardian:** lê o implante toda noite, então sempre tem os dados. Também escuta o rádio ao vivo e percebe na hora um aparelho estranho tentando falar com o implante.
- **Celular:** recebe os dados só nas noites em que está perto do Guardian. Hoje ele só carrega pacotes fechados para o hospital e não consegue lê-los. Para a IA rodar nele, o celular teria que **abrir** esses pacotes, e os dados de saúde ficariam abertos no celular.
- **Nuvem:** precisa que o celular esteja perto do Guardian **e** com internet. A ordem de ligar o escudo tem que fazer o caminho de volta, também pelo celular.

### O que o simulador mostrou

Pegamos os alarmes que a IA do paciente deu nos ataques do capítulo 7 e repetimos como se ela rodasse em cada lugar. Para o celular e a internet, usamos **suposições**: celular perto do Guardian em 90% das noites, internet em 95%, e uma chance de 1% por noite de o celular sumir por 3 a 7 dias (viagem, perda, celular quebrado). Dos 306 ataques ativos, a IA pegou 268.

| | No Guardian | No celular | Na nuvem |
|---|---|---|---|
| Alarme e escudo na mesma noite | 100% | 86% | 81% |
| Alarme só depois que o ataque acabou | 0% | 14% | 19% |
| Maior atraso | 0 noites | 5 noites | 5 noites |
| Dados de saúde que saem do Guardian por ano | cerca de 400 bytes (só os alarmes) | cerca de 17.500 bytes, abertos no celular | cerca de 17.500 bytes, pela internet |
| Funciona sem internet | sim | sim | não |
| Escuta o rádio ao vivo | sim | não | não |

Quase todos os ataques simulados duram **uma noite só**. Então qualquer atraso significa que o alarme, e o escudo, chegam quando o ataque já acabou. Com um celular menos presente (perto em 60% das noites, internet em 80%), o alarme chega tarde em 44% das vezes no celular e em 53% na nuvem. No Guardian continua em 0%.

### Ela cabe num aparelho pequeno?

Sim, com folga. Contando as operações (é uma **estimativa**, não uma medição num chip de verdade):

- **Memória:** no máximo cerca de 3 KB (3.144 bytes), contando a própria IA (96 bytes), os 60 dias guardados enquanto ela aprende e os 14 dias guardados para reaprender depois da clínica.
- **Trabalho:** a conferência diária são 48 contas, cerca de 10 milionésimos de segundo. O aprendizado inteiro leva menos de 1 milésimo de segundo.
- **Em chips de Bluetooth comuns** (fabricante Nordic Semiconductor): no nRF52840, um chip intermediário com 256 KB de memória, a IA usa 1,2% da memória. No nRF52805, o menor da linha, com 24 KB, usa 13%. A IA global maior, testada no capítulo 7, não caberia nesse chip pequeno: precisaria de 9 vezes a memória dele.

O que pesa no chip do Guardian não é a IA, e sim o resto: o Bluetooth e o ML-KEM. Por isso o Guardian provavelmente vai precisar de um chip do tamanho do nRF52840 de qualquer jeito.

### O que cada opção ganha e perde

- **No Guardian (escolhido):** alarme e escudo na mesma noite, funciona sem internet, escuta o rádio ao vivo, e os dados de saúde não saem do aparelho, só os alarmes. Perde: atualizar a IA exige atualizar o programa do Guardian, com assinatura digital (ML-DSA, a "assinatura" que prova que a atualização veio do fabricante).
- **No celular:** tem mais poder de cálculo, mas chega atrasado quando o celular está longe e deixa os dados de saúde abertos no celular, que é um cofre fraco. Isso desfaz uma regra do projeto (seção 6.2: o celular só carrega pacotes fechados).
- **Na nuvem:** permite comparar muitos pacientes e atualizar a IA sem mexer no Guardian. Mas depende da internet e chega ainda mais atrasada. O hospital já recebe a telemetria toda noite, então a perda de privacidade é menor do que parece: o que sai a mais são as contagens do rádio.

### Uma combinação possível

A IA que **decide** e liga o escudo fica no Guardian. O hospital, que já recebe os dados fechados toda noite, pode rodar uma **segunda conferência**, mais lenta, olhando muitos pacientes juntos. Se o Guardian for roubado ou quebrar, essa conferência no hospital ainda vê alguma coisa. Essa combinação não foi simulada.

### Limites desta comparação

As chances de o celular estar perto e com internet são suposições. Cada noite é tratada como um único momento, sem contar minutos. A estimativa de chip conta operações em vez de medir um chip de verdade.

## 5.8 O que é novo nesta proposta

Guardiões externos já foram propostos (Cloaker 2008, IMDGuard 2011, Amulet 2012), assim como escudos de rádio (Gollakota e colegas, 2011) e detecção de anomalias para implantes (MedMon, 2013). O novo aqui é:

- o motivo: a transição pós-quântica e o ataque "colher agora, decifrar depois";
- a combinação de ML-KEM, escudo e IA num aparelho temporário;
- a IA personalizada por paciente, pequena o bastante para um chip de baixo consumo (cerca de 3 KB de memória, seção 5.7);
- os resultados medidos em simulador, incluindo onde a proposta **não** funciona.

# 6. Modelo de ameaças do Guardian: e se atacarem o próprio guardião?

## 6.1 Por que este capítulo existe

O Guardian é o **coração** da proposta. Ele faz três coisas num aparelho só:

1. **Ponte pós-quântica:** fala com o implante pelo Bluetooth, do jeito antigo (ECDH), e com o hospital do jeito novo, que resiste ao computador quântico (ML-KEM).
2. **Escudo de rádio:** faz ruído de rádio de propósito (em inglês, *jamming*) em volta do implante durante cada troca, para ninguém conseguir gravar.
3. **IA vigia:** percebe aparelhos estranhos por perto e mudanças suspeitas no implante.

Só que um aparelho que protege também vira **alvo**. E o Guardian fica **fora do corpo**: pode ser roubado, perdido, aberto, conectado na internet e atualizado. Por isso a pergunta deste capítulo é:

> **O Guardian pode ser hackeado? Por onde? E o que acontece com o paciente se isso acontecer?**

**Resposta curta:** sim, o Guardian é **mais fácil de atacar** que o implante. Ele tem mais código, mais conexões e qualquer pessoa pode pegar nele. O objetivo do projeto não é fazer um Guardian impossível de hackear (isso não existe). O objetivo é que, **se ele for hackeado, o estrago seja pequeno**: o coração do paciente continua batendo normalmente e o atacante ganha o mínimo possível.

### O que é um "modelo de ameaças"

É uma lista organizada que responde quatro perguntas:

1. **O que estamos protegendo?** (os "tesouros")
2. **Quem pode atacar, e com que recursos?**
3. **Por onde dá para atacar?** (as "superfícies de ataque")
4. **O que fazemos para impedir ou diminuir o estrago?** (as "defesas")

## 6.2 O que estamos protegendo (os tesouros)

| Tesouro | Por que importa | Onde fica |
|---|---|---|
| **O funcionamento do marca-passo** | É a vida do paciente. Nada pode atrapalhar o estímulo do coração. | Dentro do implante. O Guardian **não controla** isso. |
| **A chave do Bluetooth com o implante (LTK)** | Quem tem essa chave lê tudo o que o implante manda, inclusive gravações antigas, **sem precisar de computador quântico**. | Dentro do Guardian. **É o tesouro mais valioso do Guardian.** |
| **As chaves do Guardian com o hospital** (ML-KEM, para fechar os pacotes, e ML-DSA, para assinar) | Quem tem essas chaves pode se passar pelo Guardian ou pelo hospital. | Dentro do Guardian e no servidor do hospital. |
| **Os dados de saúde** | Batimentos, episódios de arritmia, bateria. São dados pessoais sensíveis, protegidos pela LGPD (a lei brasileira de proteção de dados). | No Guardian (por pouco tempo) e no hospital. |
| **A bateria do implante** | Se acabar antes da hora, o paciente precisa de cirurgia para trocar o gerador. | Dentro do implante. |
| **A disponibilidade do monitoramento** | Se os dados não chegam ao hospital, um problema no coração pode passar despercebido. | Caminho Guardian → celular → hospital. |

Repare numa coisa importante: **a chave LTK passa a morar no Guardian.** Antes, ela morava no celular do paciente. Isso quer dizer que o Guardian não cria esse risco, ele **muda o risco de lugar**. Se o Guardian guardar a chave melhor do que um celular comum guarda, o paciente sai ganhando.

### Decisão de projeto: por que a chave não fica no celular

*Decidido em 20/12/2026.*

A chave LTK fica sempre com **quem conversa direto com o implante pelo Bluetooth**. Deixar a chave no celular quer dizer que o celular continua conversando com o implante, e o Guardian sai do meio da conversa. Escolhemos **não** fazer assim por três motivos:

1. **O escudo ficaria muito pior.** O Bluetooth pula entre 40 canais. Quando o Guardian é quem conversa com o implante, ele sabe em qual canal vai estar cada mensagem e faz ruído só naquele canal, naquela hora (ver 6.6). Se o celular conversasse, o Guardian não saberia o canal e teria que bloquear a faixa inteira de 2,4 GHz (a faixa de rádio do Bluetooth e do Wi-Fi). Isso gasta muito mais bateria, atrapalha o Wi-Fi e os aparelhos médicos de outras pessoas e fica ainda mais difícil de ser aprovado pela Anatel ou pela FCC (a Anatel dos Estados Unidos).
2. **O celular é um cofre pior.** Ele tem dezenas de apps, fica sempre ligado à internet, pode pegar vírus, se perde com frequência, e o sistema dele é controlado por outra empresa (Google ou Apple), não pelo projeto. O Guardian é um aparelho simples, feito só para isso, com um chip de segurança (*secure element*, o mesmo tipo de chip que protege as chaves de cartões de banco).
3. **A IA veria menos.** Fora da conversa, o Guardian só "ouviria de longe" o rádio e não leria os dados do implante diretamente. A camada 2 da IA (vigia do implante: bateria, configurações, batimentos) ficaria dependente do celular.

**Alternativa considerada e descartada: "Guardian simplificado".** O celular guardaria a chave e faria o ML-KEM com o hospital (um app consegue fazer isso), e o Guardian seria só escudo + IA. Seria mais barato e mais fácil de construir, mas teria um escudo mais fraco e a chave num lugar menos seguro. Fica registrada como opção para comparação no estudo.

**O papel do celular no projeto:** só **carteiro**. Ele leva ao hospital o pacote que o Guardian já fechou com ML-KEM, sem conseguir abrir (ver 6.5.4).

## 6.3 Quem pode atacar

| Atacante | O que tem | O que quer |
|---|---|---|
| **Curioso / ladrão comum** | Pega o Guardian perdido ou roubado. Pouco conhecimento técnico. | Revender o aparelho, bisbilhotar. |
| **Hacker com equipamento** | Um rádio que se programa pelo computador para ouvir quase qualquer frequência (SDR), ferramentas para abrir chips, tempo. | Ler dados, achar falhas, provar que consegue. |
| **Alguém próximo do paciente** | Acesso físico frequente ao Guardian (mora junto, cuida do paciente). | Vigiar, prejudicar. |
| **Grupo criminoso** | Dinheiro, equipes, ataques pela internet em massa. | Pedir resgate (travar os sistemas e cobrar para destravar, o chamado *ransomware*), vender dados. |
| **Governo** | Computador quântico (nos primeiros anos, só eles devem ter, ver seção 4.5), acesso à cadeia de fabricação. | Espionar pessoas específicas, "colher agora, decifrar depois". |

## 6.4 O que o Guardian faz, e quando: a linha do tempo

Para saber onde ele pode ser atacado, primeiro precisamos saber **o que ele faz em cada momento**.

### Antes de tudo: preparação na clínica (uma vez só)

1. O Guardian sai da fábrica com **chaves próprias** gravadas num chip de segurança (*secure element*, o mesmo tipo de chip que guarda as chaves de cartões de banco). Essas chaves nunca saem do chip.
2. Na clínica, o Guardian é **cadastrado no hospital**: o hospital guarda a chave pública de assinatura do Guardian (ML-DSA), e o Guardian guarda a chave pública do hospital. Assim, cada um consegue conferir que uma mensagem veio mesmo do outro.
3. **Pareamento com o implante**, numa sala controlada, com o **escudo ligado** e o aparelho bem perto do paciente. A chave LTK nova nunca passou pelo ar sem proteção.
4. O celular antigo do paciente é **descadastrado** do implante, se o implante permitir (não sabemos se permite; ver 6.8).
5. **Período de aprendizado da IA:** nos primeiros 60 dias, a IA aprende o que é normal para aquele paciente (quantas conexões por dia, padrão de batimentos, ritmo de gasto da bateria). Depois, o que ela aprendeu fica congelado (ver seção 5.6).

### Uma troca normal (por exemplo, uma vez por noite)

| Passo | O que acontece | Quanto tempo (estimativa) |
|---|---|---|
| 1. Checagem | O Guardian confere se a bateria dele está boa. A IA escuta o rádio em volta para ver se há aparelhos estranhos transmitindo. | Alguns segundos |
| 2. Escudo liga | O Guardian começa a fazer ruído em volta do implante. | Instantâneo |
| 3. Conexão | O Guardian se conecta ao implante usando a chave LTK guardada. A conversa vai embaralhada (cifrada com AES). | Menos de 1 segundo |
| 4. Leitura | Lê **só** dados: bateria, batimentos, episódios de arritmia, configurações atuais. Nunca manda comando de programação. | Alguns segundos |
| 5. Escudo desliga | Desconecta do implante e para o ruído. | Instantâneo |
| 6. IA analisa | Compara os dados novos com o padrão do paciente (bateria caindo rápido? configuração mudou sem consulta?). | Segundos |
| 7. Envio | Empacota os dados, fecha o pacote com ML-KEM (só o hospital abre), assina com ML-DSA (prova que veio deste Guardian) e manda pelo celular ou Wi-Fi até o hospital. O celular só carrega o pacote fechado, não consegue ler. | Segundos |
| 8. Confirmação | O hospital responde com um "recebido" assinado. Só então o Guardian apaga a cópia local. | Segundos |

### O tempo todo, em segundo plano

- **IA vigia do rádio:** escuta de vez em quando (para economizar bateria) se algum aparelho desconhecido está tentando falar com o implante. Se achar, **avisa o paciente e o hospital** e **liga o escudo sozinho** por um tempo curto (decisão de 22/12/2026; ver seção 5.6). A IA roda no próprio Guardian (decisão de 23/12/2026; ver seção 5.7). Na clínica, em "modo clínica", ela só avisa.

### De vez em quando

- **Atualização do Guardian:** chega uma versão nova do programa. O Guardian só instala se a assinatura digital do fabricante (ML-DSA) estiver certa e se a versão for **mais nova** que a atual. Nunca instala no meio de uma troca.
- **Bateria do Guardian baixa:** avisa o paciente com dias de antecedência.

### Quando algo dá errado

- **Guardian perdido ou roubado:** o paciente avisa; o hospital **bloqueia as chaves** daquele Guardian; um Guardian novo é pareado na clínica.
- **Guardian quebrado ou sem bateria:** o implante continua funcionando normalmente. O monitoramento fica parado até o Guardian voltar.

## 6.5 As superfícies de ataque

Para cada superfície: **como é o ataque**, **qual o estrago** e **quais defesas** usamos. O estrago usa três níveis:

- 🔴 **Alto:** pode afetar a saúde do paciente ou abrir os dados de muita gente.
- 🟠 **Médio:** vaza dados de um paciente ou para o monitoramento.
- 🟢 **Baixo:** incomoda, mas não vaza nada nem afeta a saúde.

### 6.5.1 Roubo ou perda do Guardian

**O ataque:** alguém pega o Guardian e tenta tirar as chaves de dentro dele, abrindo o aparelho, ligando fios nos pinos de teste que o chip usa na fábrica (a "porta de depuração") ou medindo o consumo de energia do chip enquanto ele faz contas (ataque de "canal lateral").

**O estrago:** 🟠 a 🔴
- Se conseguir a **chave LTK**: lê tudo o que o implante mandar dali em diante e decifra gravações antigas daquele implante, **sem computador quântico**. Também consegue se conectar ao implante como se fosse o Guardian.
- Se conseguir as **chaves do Guardian com o hospital** (a "identidade" do Guardian): pode mandar dados falsos ao hospital em nome do paciente. *Essas chaves moram no Guardian, então protegê-las é papel do Guardian (secure element). O papel do hospital é bloquear a identidade de um Guardian roubado e desconfiar de dados que não fazem sentido. Já as chaves do próprio servidor do hospital são responsabilidade do hospital e ficam fora do escopo (ver 6.5.4).*
- Lê os dados de saúde que estiverem guardados.

**As defesas:**
- **Chaves no secure element:** as chaves com o hospital nunca saem do chip de segurança, nem para o processador principal. Esse tipo de chip é feito para resistir a quem tenta abrir.
- **Problema honesto com a LTK:** o chip Bluetooth precisa da LTK para embaralhar a conversa. Então, durante a conexão, a LTK precisa estar no chip Bluetooth. A defesa é: a LTK fica guardada cifrada no secure element e só é entregue ao chip Bluetooth na hora da troca, sendo apagada depois. Isso **dificulta**, mas um atacante com laboratório ainda pode conseguir.
- **Portas de depuração travadas** na fábrica.
- **Dados de saúde cifrados** dentro do Guardian e apagados depois que o hospital confirma o recebimento.
- **Bloqueio remoto:** o paciente avisa e o hospital revoga as chaves do Guardian roubado.
- **Novo pareamento** do implante com um Guardian novo, na clínica. *Depende de o implante conseguir "esquecer" o Guardian antigo, o que não sabemos (6.8).*

**Como diminuir ainda mais o risco da LTK** *(acrescentado em 20/12/2026)*

Não dá para tirar a chave de dentro do Guardian, porque ele precisa dela para falar com o implante. Mas dá para fazer com que **roubar o aparelho não signifique roubar a chave**, e que uma chave roubada **valha pouco e por pouco tempo**:

1. **Só funciona no corpo do paciente.** O Guardian tem um sensor de contato com a pele (como o Apple Watch, que trava quando sai do pulso). Se for tirado do corpo, ele **trava a chave** e só destrava com um PIN ou na clínica. Uma versão mais avançada: o Guardian mede o batimento pela pele e compara com o ritmo que o implante informa. Se não bater, ele não está no paciente certo.
2. **Apaga tudo se for aberto.** Sensores dentro da caixa percebem a abertura, luz, mudança brusca de temperatura ou de voltagem e **apagam as chaves na hora**. É o mesmo truque das maquininhas de cartão de banco.
3. **Trocar a chave em toda consulta.** O paciente já vai à clínica a cada 6 a 12 meses. Em cada consulta, o Guardian é pareado de novo (com escudo) e ganha uma LTK nova. Assim, uma chave roubada vale **no máximo até a próxima consulta**.
4. **O passado já fica protegido pelo escudo.** Para usar a LTK roubada contra o passado, o atacante precisaria ter **gravado** as trocas antigas. Como toda troca acontece com o escudo ligado, as gravações antigas são quase só ruído. Então a LTK roubada ameaça principalmente o **futuro**, até o bloqueio e o novo pareamento.
5. **Guardar pouco dado.** O Guardian apaga os dados de saúde depois que o hospital confirma o recebimento. Quem roubar o aparelho encontra quase nada guardado.
6. **Chip que esconde a chave até do próprio programa.** Alguns chips Bluetooth mais novos têm uma área de chaves que entrega a chave direto ao circuito de AES, sem que o programa consiga lê-la. *Precisa ser verificado se isso funciona para a LTK do Bluetooth; fica como pergunta de pesquisa.*

Com isso, o ataque passa de "roubar o aparelho e ler a chave" para "roubar o aparelho **enquanto está no corpo do paciente**, abrir sem disparar os sensores e usar a chave antes da próxima consulta ou do bloqueio". Continua possível para um laboratório bem equipado, mas fica muito mais caro e com muito menos ganho.

### 6.5.2 Firmware (o programa do Guardian)

**O ataque:**
- Instalar um programa falso no Guardian (pelo ar, pelo cabo USB ou abrindo o aparelho).
- Instalar uma versão **antiga e oficial** que tinha uma falha conhecida (ataque de "volta de versão", ou *rollback*).
- Explorar um defeito no programa (por exemplo, na parte do programa que faz o Bluetooth funcionar, como aconteceu com as falhas SweynTooth em 2020).

**O estrago:** 🔴 Um Guardian com programa falso pode fazer tudo o que o hardware dele consegue: ler o implante, mandar dados falsos ao hospital, usar o escudo contra o paciente (6.5.5) e **tentar mandar comandos ao implante**.

**Um ponto muito importante:** a regra "o Guardian só lê, nunca programa" é uma regra **do programa do Guardian**. O implante não sabe que o Guardian prometeu ser só leitura. Se o programa for trocado, essa promessa some. O que segura o estrago, nesse caso, é **o que o próprio implante permite** para esse tipo de pareamento. Hoje, os apps de paciente (como o app de celular da Medtronic) parecem ter permissão só de leitura, e a programação exige o programador da clínica. Se for assim, mesmo um Guardian hackeado não consegue reprogramar o implante. *Isso é uma hipótese: os fabricantes não publicam as permissões.*

**As defesas:**
- **Inicialização segura (*secure boot*):** ao ligar, o chip confere a assinatura do programa antes de rodar. Programa sem assinatura válida não roda.
- **Atualizações assinadas com ML-DSA:** a assinatura é pós-quântica, então nem um computador quântico consegue falsificar uma atualização.
- **Contador anti-volta de versão:** o chip guarda o número da versão mais nova já instalada e recusa versões mais antigas.
- **Separar as funções em partes diferentes:** a parte que fala com o implante, a parte que fala com a internet e o secure element ficam em processadores separados. Se a parte da internet for invadida, ela não consegue mexer direto no rádio do implante.
- **Programa de Bluetooth reduzido:** o Guardian só precisa de poucas funções do Bluetooth. Menos código, menos falhas.

### 6.5.3 O Bluetooth com o implante

**O ataque:**
- **Gravar o pareamento** para quebrar com computador quântico depois ("colher agora, decifrar depois"). É o problema que originou todo o projeto.
- **Fingir ser o implante** para o Guardian, mandando dados falsos (por exemplo, dizer que está tudo bem quando não está).
- **Repetir mensagens antigas** gravadas (*replay*).
- **Puxar conversa com o implante o tempo todo** para gastar a bateria dele (ataque de esgotamento de bateria, mostrado por Halperin e colegas em 2008).

**O estrago:** 🟠 a 🔴

**As defesas:**
- **Escudo ligado em todo pareamento e em toda troca.**
- **Pareamento só na clínica**, em local controlado e de perto.
- **Usar o modo "Secure Connections" do Bluetooth**, que protege contra quem tenta se passar por outro aparelho (o modo antigo, chamado *Legacy*, já pode ser quebrado hoje, mesmo sem computador quântico).
- **A conexão cifrada com a LTK** já impede que um impostor sem a chave consiga falar com o Guardian, e o Bluetooth numera os pacotes, o que atrapalha quem tenta repetir mensagens antigas (*replay*).
- **Limite de frequência:** o Guardian tem um limite de quantas vezes por dia pode se conectar ao implante. Assim, nem um Guardian com defeito vira um "ladrão de bateria".
- **IA (parte que vigia o implante):** se os dados do implante não batem com o padrão do paciente, o Guardian avisa o hospital.

### 6.5.4 O caminho até o hospital (celular, Wi-Fi, servidor)

**O ataque:**
- Vírus no celular do paciente, que tenta ler ou mudar o pacote no caminho.
- Servidor falso fingindo ser o hospital.
- Derrubar a internet ou o celular para os dados não chegarem.
- Invadir o servidor do hospital.

**O estrago:** 🟢 a 🔴. Pelo caminho, o atacante só consegue **atrasar** os dados. Já o servidor do hospital, se invadido, abre os dados de **todos os pacientes** de uma vez (🔴).

**As defesas:**
- **Pacote fechado de ponta a ponta com ML-KEM:** o pacote é fechado no Guardian e só abre no hospital. O celular é só um "carteiro" que não consegue abrir a carta.
- **Assinatura digital (ML-DSA) nos dois sentidos:** o Guardian só aceita respostas assinadas pelo hospital verdadeiro (a chave pública do hospital foi gravada na clínica). O hospital só aceita pacotes assinados pelo Guardian cadastrado.
- **Número e horário em cada pacote**, para ninguém conseguir reenviar um pacote antigo como se fosse novo.
- **Fila local:** se a internet cair, o Guardian guarda os dados (cifrados) e manda depois. Se ficar tempo demais sem enviar, avisa o paciente.
- **O servidor do hospital fica fora do escopo** deste estudo, mas precisa ser citado como risco: o Guardian protege o caminho, não o destino.

### 6.5.5 O escudo usado contra o paciente

**O ataque:** um Guardian hackeado (ou com defeito) liga o escudo quando não deveria, ou não desliga.

**O estrago:** 🟠
- **Bloqueia a comunicação do implante** com o programador da clínica e com qualquer monitor. Numa consulta ou numa emergência, o médico pode não conseguir falar com o implante na hora.
- **Atrapalha outros aparelhos por perto** que usam a mesma faixa de rádio: Wi-Fi, fones, e também **outros aparelhos médicos** (bombas de insulina e sensores de glicose com Bluetooth), inclusive de outras pessoas.
- **Acaba com a bateria do próprio Guardian.**
- **Não para o marca-passo:** o estímulo do coração não depende de rádio. O implante continua funcionando.

**As defesas:**
- **Limite gravado no hardware, não no programa:** um circuito simples desliga o transmissor do escudo depois de alguns segundos, independente do que o programa mandar. Mesmo um programa hackeado não consegue manter o escudo ligado.
- **Potência baixa:** o escudo só precisa cobrir alguns metros em volta do paciente.
- **"Modo clínica":** na clínica e no hospital, o escudo automático fica desligado e a IA só avisa.
- **Botão físico para desligar o Guardian**, que o paciente ou um médico pode usar em emergência.
- **Aviso visível** (luz) sempre que o escudo estiver ligado.

### 6.5.6 Enganar a IA

**O ataque:**
- **Imitar o normal:** o atacante faz o aparelho dele parecer com o celular do paciente ou com o tablet da clínica, para a IA não estranhar.
- **Envenenar o aprendizado:** se a IA continua aprendendo com o tempo, o atacante muda as coisas bem devagar, até a IA achar que o estranho é normal.
- **Gerar alarmes falsos de propósito:** fazer a IA disparar o tempo todo, para o escudo ligar sem parar (gastando bateria) ou para o paciente se cansar e ignorar os alertas.
- **Esconder-se:** um espião que só grava em silêncio não emite nada. **Nenhuma IA consegue perceber.**

**O estrago:** 🟢 a 🟠. A IA não controla o implante; ela só **avisa** e **liga o escudo**. Então enganar a IA tira uma camada de proteção, mas não dá ao atacante controle de nada.

**As defesas:**
- **A IA nunca decide sozinha nada perigoso.** Ela só pode avisar e ligar o escudo, e o escudo tem um limite de tempo gravado no circuito, que nenhum programa consegue passar.
- **Regras fixas junto com a IA:** algumas coisas sempre geram alerta, não importa o que a IA ache (por exemplo, uma configuração do implante que mudou sem consulta marcada).
- **Aprendizado congelado:** o padrão do paciente é aprendido nos primeiros 60 dias e depois não muda sozinho. A única exceção é depois de uma visita à clínica: a IA reaprende só o batimento e a estimulação, que o médico pode ter ajustado (seção 5.6). Assim, ninguém consegue "ensinar" a IA aos poucos que um ataque é normal.
- **Limite de alarmes:** se houver alarmes demais, o Guardian avisa o hospital ("algo estranho está acontecendo") em vez de ligar o escudo sem parar.
- **Escudo em toda troca, sem exceção:** contra o espião silencioso, a defesa não é a IA, é o escudo.

### 6.5.7 Cadeia de suprimentos (fabricação e entrega)

**O ataque:**
- Um chip com função escondida, vindo de um fornecedor.
- Uma biblioteca de código com falha ou com porta dos fundos.
- Um Guardian falsificado vendido como verdadeiro.
- **Roubo da chave de assinatura do fabricante:** com ela, o atacante consegue assinar atualizações falsas para **todos** os Guardians.

**O estrago:** 🔴. É o ataque mais difícil, mas o que atinge mais gente de uma vez.

**As defesas:**
- **Chave de assinatura guardada num cofre eletrônico** (HSM, um aparelho feito só para guardar chaves), e de preferência exigindo **mais de uma pessoa** para assinar uma atualização.
- **Lista de todos os componentes do programa** (SBOM, uma espécie de "lista de ingredientes" do software). Nos EUA, isso já é exigido por lei para aparelhos médicos conectados (seção 524B da lei de alimentos e medicamentos, em vigor desde 2023).
- **Cada Guardian tem identidade própria** no secure element, cadastrada no hospital. Um Guardian falso não consegue se cadastrar.
- **Atualização em etapas:** primeiro em poucos aparelhos, depois em todos.

### 6.5.8 Bateria do Guardian acabando

**O ataque:** não é exatamente um ataque; pode só acontecer. Mas um atacante também pode **forçar** a bateria a acabar (alarmes falsos que ligam o escudo, conexões falsas que acordam o rádio).

**O estrago:** 🟢 a 🟠. **O marca-passo continua funcionando.** O que para é o monitoramento e a proteção. Durante esse tempo, o implante fica como estava antes do Guardian existir.

**As defesas:**
- **Aviso com dias de antecedência** e aviso ao hospital se o Guardian sumir.
- **Prioridade de energia:** com bateria baixa, o Guardian corta primeiro a vigia contínua da IA e mantém só as trocas com escudo.
- **Limite de alarmes** (6.5.6) contra quem tenta gastar a bateria de propósito.
- **Falha segura** (*fail-safe*): sem bateria, o Guardian simplesmente para. Ele nunca deixa o implante num estado diferente.

## 6.6 Os limites reais do escudo

O escudo é a parte mais inovadora e, ao mesmo tempo, a mais frágil da proposta. Precisamos ser honestos sobre cinco limites.

### 1. A lei restringe bloqueadores de sinal

Bloqueadores de rádio são proibidos para pessoas comuns no Brasil (Anatel) e nos EUA (FCC). Este é um estudo de **criptografia e segurança**, não um projeto de produto: por isso a questão legal não é tratada aqui como limite técnico, e sim no [Aviso final](#aviso). O que importa para a segurança é a consequência técnica: o escudo precisa ter **potência baixa e tempo curto**, o que já está nas defesas da seção 6.5.5.

### 2. O Bluetooth muda de canal o tempo todo

- O Bluetooth de baixa energia (BLE) pula entre **40 canais** (como estações de rádio diferentes) na faixa de 2,4 GHz. O escudo original (Gollakota e colegas, MIT, 2011) foi pensado para a banda MICS, que é estreita, e não para o BLE.
- **A boa notícia:** o Guardian é quem comanda a conexão, então ele **sabe** para qual canal o implante vai pular a cada momento. Ele pode fazer ruído só naquele canal, naquela hora, em vez de bloquear a faixa toda. Isso gasta menos energia e atrapalha menos os vizinhos. O Cenário G (capítulo 7) confirmou: dá a mesma proteção com 37 vezes menos potência total. Ele também mostrou que os pulos sozinhos não protegem nada, porque os dados para acompanhá-los viajam abertos no começo de cada conexão.
- **A má notícia:** para ouvir o implante enquanto faz ruído no mesmo canal, o Guardian precisa "subtrair" o próprio ruído do que recebe (como um fone com cancelamento de ruído). Isso é difícil de fazer num aparelho pequeno e com bateria. **Nunca foi testado com BLE.** Pelo modelo físico do simulador (Cenário F, capítulo 7), o Guardian precisaria apagar de 52 a 72 dB do próprio ruído, ou seja, deixá-lo de 100 mil a 10 milhões de vezes mais fraco dentro dele mesmo.

### 3. Bateria

- Transmitir ruído gasta energia. Ligar o escudo só durante a troca (alguns segundos por noite) ajuda muito.
- Mas, se a IA ligar o escudo cada vez que perceber algo estranho, o gasto cresce. É por isso que o escudo tem limite de tempo no hardware (6.5.5).
- **Quanto exatamente gasta, só um protótipo vai dizer.**

### 4. Ataques com várias antenas (MIMO)

- Tippenhauer e colegas (IEEE S&P, 2013) mostraram que um atacante com **duas ou mais antenas** pode separar o sinal do implante do ruído do escudo, usando a direção de onde cada um vem.
- O escudo funciona melhor quando o Guardian está **bem perto** do implante (encostado no peito), porque aí o sinal e o ruído vêm praticamente do mesmo lugar, o que dificulta essa separação. Mas não impede.
- **O simulador confirmou (Cenário F, capítulo 7):** contra um receptor comum, o escudo não deixou gravar nada. Contra um espião com várias antenas que apaga parte do ruído, o espião quebrou 5% dos pareamentos com o escudo em potência normal e 31% com o escudo fraco.
- **Conclusão:** o escudo **encarece e dificulta** a gravação; ele **não é uma parede**.

### 5. O escudo só protege o que o Guardian vê

- O escudo só está ligado durante as trocas que o próprio Guardian faz.
- Se o implante falar com **outro** aparelho (o programador da clínica, um aparelho de um atacante), o escudo não está lá, a não ser que a IA perceba e ligue.

### Um detalhe que ajuda o escudo

Para quebrar o ECDH com um computador quântico, o espião precisa gravar **as duas chaves públicas** do pareamento: a do Guardian e a do implante. Se o escudo cobrir só o que o implante transmite, a chave pública do implante fica escondida, e a do Guardian, sozinha, não serve para nada. Ou seja, **o escudo não precisa ser perfeito nos dois sentidos**: basta proteger bem o lado do implante. *Isso era uma análise nossa, e o simulador confirmou no Cenário D (capítulo 7): o escudo só bloqueia o que o implante transmite, e mesmo assim protege o pareamento.*

## 6.7 Resumo: o mapa das ameaças

| Superfície | Ataque principal | Estrago | Defesa principal | Sobra algum risco? |
|---|---|---|---|---|
| Roubo / perda | Tirar a chave LTK do aparelho | 🟠 a 🔴 | Secure element, portas travadas, bloqueio remoto, novo pareamento | Sim: laboratório bem equipado ainda consegue a LTK |
| Firmware | Programa falso ou versão antiga | 🔴 | Inicialização segura, assinatura digital, recusa de versões antigas, partes separadas | Pouco, se a chave de assinatura estiver segura |
| BLE com o implante | Gravar o pareamento; gastar a bateria | 🟠 a 🔴 | Escudo, pareamento na clínica, Secure Connections, limite de conexões | Sim: a matemática do ECDH continua fraca |
| Caminho até o hospital | Ler ou mudar o pacote; servidor falso | 🟢 (caminho) / 🔴 (servidor) | Pacote fechado com ML-KEM, assinatura digital nos dois sentidos | Sim: invasão do servidor do hospital (fora do escopo) |
| Escudo contra o paciente | Bloquear a clínica e outros aparelhos | 🟠 | Limite de tempo no hardware, potência baixa, modo clínica, botão físico | Pouco |
| Enganar a IA | Imitar o normal, envenenar, alarme falso | 🟢 a 🟠 | IA só avisa; regras fixas; aprendizado congelado | Sim: o espião silencioso é invisível |
| Cadeia de suprimentos | Roubar a chave de assinatura; chip falso | 🔴 | Cofre de chaves (HSM), assinatura por mais de uma pessoa, lista de componentes, identidade por aparelho | Sim: é o ataque mais difícil de impedir totalmente |
| Bateria do Guardian | Acabar (sozinha ou forçada) | 🟢 a 🟠 | Avisos, prioridade de energia, limite de alarmes | Não afeta o marca-passo |

### As regras de ouro do Guardian

1. **Se o Guardian falhar, o paciente fica como estava antes dele existir.** O coração nunca depende do Guardian.
2. **Só leitura**, garantida no programa **e**, se possível, pelas permissões do próprio implante.
3. **Nada perigoso fica só no programa:** o limite do escudo e o limite de conexões ficam no hardware.
4. **Chaves nunca saem do chip de segurança** (com a exceção honesta da LTK durante a troca).
5. **A IA avisa, não manda.**
6. **Tudo o que o Guardian recebe de fora precisa ter assinatura digital** (ML-DSA).

## 6.8 Perguntas que este capítulo deixa em aberto

Seguindo a ideia da seção 4.6, estas são perguntas bem fundamentadas que ainda não têm resposta pública:

1. **O implante consegue "esquecer" um aparelho pareado?** Se o Guardian for roubado, dá para tirar ele da lista do implante sem ir à clínica? Sem isso, a LTK roubada vale até o próximo pareamento.
2. **Que permissões o implante dá a um aparelho do tipo "paciente"?** Se for só leitura, um Guardian hackeado não consegue reprogramar o implante. Se não for, o risco muda muito.
3. **Quantos aparelhos o implante aceita pareados ao mesmo tempo?** O celular antigo do paciente continua com acesso depois que o Guardian chega?
4. **O escudo no BLE funciona com um aparelho pequeno?** Dá para ouvir o implante e fazer ruído no mesmo canal ao mesmo tempo, com bateria de vestível?
5. **Um regulador (Anatel, FCC) aceitaria um escudo médico de potência muito baixa?** Existe algum precedente?

## Fontes deste capítulo

- Halperin, D. et al. (2008). *Pacemakers and Implantable Cardiac Defibrillators: Software Radio Attacks and Zero-Power Defenses*. IEEE S&P. (ataque de esgotamento de bateria)
- Gollakota, S. et al. (2011). *They Can Hear Your Heartbeats: Non-Invasive Security for Implantable Medical Devices*. ACM SIGCOMM. (o escudo original)
- Tippenhauer, N. O.; Malisa, L.; Ranganathan, A.; Capkun, S. (2013). *On Limitations of Friendly Jamming for Confidentiality*. IEEE S&P. https://publications.cispa.saarland/2684
- Zhang, M.; Raghunathan, A.; Jha, N. K. (2013). *MedMon: Securing Medical Devices Through Wireless Monitoring and Anomaly Detection*. IEEE TBioCAS.
- Anatel. Resolução nº 760, de 6 de fevereiro de 2023 (bloqueadores de sinais de radiocomunicações). https://www.normasbrasil.com.br/norma/resolucao-760-2023_442215.html
- FDA. *Cybersecurity in Medical Devices: Quality System Considerations and Content of Premarket Submissions* (2025) e seção 524B do FD&C Act. https://www.fda.gov/medical-devices/digital-health-center-excellence/cybersecurity-medical-devices-frequently-asked-questions-faqs
- Medtronic. Boletim de segurança sobre SweynTooth (2020).

# 7. Resultados do simulador

## 7.1 Resposta curta

A pergunta do capítulo 2 era: **dá para proteger quem já tem o implante usando um aparelho externo, ou o trecho sem fio entre o implante e o Guardian deixa isso impossível?**

A resposta do simulador é: **sim, em grande parte, mas não completamente.**

- **Guardian → hospital: protegido.** Nenhum pacote selado com ML-KEM-768 foi aberto pelo atacante, em nenhum cenário.
- **Implante → Guardian: continua ECDH.** O Guardian sozinho não muda nada nesse trecho. Só o escudo de rádio pode impedir que um gravador pegue o que o algoritmo de Shor precisa, e o resultado depende muito de onde o espião está, do tipo de receptor dele e da profundidade do implante (seção 7.5).
- **Ataques ativos não são impedidos, só avisados.** O Guardian é somente leitura e não muda as regras do implante. A IA e as regras detectam a maioria dos ataques conhecidos.
- **Nada detecta um gravador silencioso.**

## 7.2 Como os testes foram feitos

O simulador foi escrito em Python e está no repositório LatticeHeart. Ele tem quatro partes:

1. **Protocolo e criptografia:** as três fases do pareamento BLE Secure Connections (ECDH P-256), com a ordem, o tamanho e o estado (aberto ou cifrado) reais de cada mensagem. Do lado do hospital, ML-KEM-768 (FIPS 203).
2. **Aparelhos como objetos:** implante, Guardian (somente leitura, guarda a chave do implante), celular (só carrega pacotes selados) e hospital.
3. **Atacante quântico simulado:** como ainda não existe computador quântico capaz de rodar Shor, um "oráculo" faz esse papel: ele devolve a chave privada de qualquer chave pública ECDH que o atacante tenha gravado. O oráculo **nunca** funciona contra ML-KEM. O atacante só usa o que a antena dele gravou.
4. **Paciente sintético:** bateria, batimento médio, mínimo e máximo, porcentagem de estimulação, impedância do eletrodo e episódios de arritmia. Os valores são inventados e não vêm de nenhum paciente real nem de nenhum fabricante.

Todos os resultados abaixo podem ser repetidos com os scripts do repositório (seção 7.9). O código tem 145 testes automáticos, que executam cerca de 99% das linhas.

## 7.3 Cenário A: como é hoje

O leitor (app do celular) pareia direto com o implante e lê uma noite de telemetria.

| Medida | Resultado |
|---|---|
| Bytes no ar (pareamento + uma noite) | 324 |
| Bytes em claro | 246 (76%) |
| Chaves públicas ECDH em claro | 2, de 64 bytes cada |
| O atacante do futuro reconstruiu a chave? | Sim |
| O que ele leu | Exatamente o que o implante enviou |

A leitura de uma noite ocupa só 18 bytes (12 de cabeçalho e 6 por episódio de arritmia). É pouco, mas revela bateria, ritmo cardíaco e arritmias do paciente.

## 7.4 Cenários B e C: o Guardian sem escudo, e anos com a mesma chave

**Cenário B.** Com o Guardian no meio, o trecho até o hospital passa a usar ML-KEM. Cada leitura de 12 bytes vira um pacote selado de 1.128 bytes (1.088 do ML-KEM, 12 de *nonce*, um número usado uma única vez, e 16 do selo que mostra se alguém mexeu no pacote). O atacante gravou todos os pacotes do celular e abriu **0**. Mas o trecho implante → Guardian continua igual ao Cenário A: sem escudo, o atacante lê **todas** as noites.

**Cenário C.** O implante pareia uma vez e usa a mesma chave de longo prazo (LTK) por anos.

| Depois de | Noites expostas | Pareamentos que o atacante precisa quebrar |
|---|---|---|
| 1 ano | 365 | 1 |
| 5 anos | 1.825 | 1 |
| 10 anos | 3.650 | 1 |

Quebrar **um** pareamento abre **todas** as noites gravadas com ele. É por isso que o pareamento é o momento mais importante para proteger.

## 7.5 Cenários D, E, F e G: o escudo de rádio

**Cenário D.** O Guardian liga o escudo em toda troca que ele inicia, inclusive no pareamento feito na clínica. Para cada força de escudo, foram simulados 1.000 pacientes, cada um com pareamento e 10 noites. "Efetividade" é a chance de um pacote do implante chegar ao espião estragado demais para ser gravado. É uma **suposição**, que resume distância, antenas e potência.

| Efetividade do escudo | Pareamentos quebrados | Noites lidas |
|---|---|---|
| 0% (sem escudo) | 100% | 100% |
| 50% | 24,4% | 5,9% |
| 75% | 6,4% | 0,4% |
| 90% | 1,0% | 0,0% |
| 99% | 0,0% | 0,0% |

O motivo de funcionar: para reconstruir a chave, o atacante precisa da chave pública **do implante**. Se ela não for gravada, nem Shor resolve. Isso confirma a ideia do capítulo 6 de que o escudo só precisa esconder o lado do implante.

**Cenário E.** O Cenário D sorteia cada pacote separadamente, como uma moeda por pacote. Isso é otimista, porque a sorte de um espião real não muda pacote a pacote. O Cenário E mantém a mesma perda média de pacotes e muda só **como a perda se agrupa**:

- **independente:** cada pacote é uma moeda separada (o modelo do Cenário D);
- **por troca:** a sorte é sorteada uma vez por noite, e o espião pega a troca inteira ou nada;
- **posição fixa:** a sorte é sorteada uma vez para sempre. É o vizinho com uma boa antena, que sempre consegue ou nunca consegue.

| Escudo | Espião | Pareamentos quebrados | Noites lidas |
|---|---|---|---|
| 50% | independente | 27,6% | 6,7% |
| 50% | por troca | 47,0% | 24,0% |
| 50% | posição fixa | 50,5% | 50,5% |
| 90% | independente | 1,2% | 0,0% |
| 90% | por troca | 9,0% | 0,8% |
| 90% | posição fixa | 9,2% | 9,2% |
| 99% | independente | 0,0% | 0,0% |
| 99% | por troca | 0,2% | 0,0% |
| 99% | posição fixa | 0,7% | 0,7% |

**Este é o resultado mais importante do estudo sobre o escudo.** Contra um espião bem posicionado, um escudo de 90% não protege todo mundo um pouco. Ele protege 9 em cada 10 pacientes por completo e deixa o décimo **totalmente exposto, em todas as noites**. Para esse espião, a porcentagem de pareamentos quebrados é simplesmente 100% menos a efetividade do escudo. Ou seja, a efetividade vira a porcentagem de pacientes protegidos, e o escudo precisa chegar perto de 100% para valer a pena contra um ataque direcionado. A situação real fica em algum lugar entre as três linhas, e ninguém sabe ainda onde.

**Cenário F: o escudo com física de rádio.** Os cenários D e E usam uma "efetividade" chutada. O Cenário F troca esse número por um modelo físico simples. O pacote do implante e o ruído do Guardian viajam até o espião e enfraquecem com a distância, com o corpo (o sinal sai de dentro do peito) e com o desvanecimento (variações lentas de uma noite para outra e rápidas a cada pacote). O espião só grava um pacote se o sinal do implante ficar pelo menos 10 dB acima do ruído que chega junto. O **dB** (decibel) compara intensidades: cada 10 dB a mais quer dizer 10 vezes mais forte, então 10 dB é 10 vezes, 20 dB é 100 vezes e 30 dB é 1.000 vezes. A potência do escudo aparece em **dBm**: 0 dBm é 1 miliwatt, a potência de um Bluetooth comum, 10 dBm é 10 vezes isso e −10 dBm é 10 vezes menos. Ele está sempre no melhor lugar para ele, do lado oposto ao Guardian, com uma antena direcional de 10 dB. Testamos dois espiões: um receptor comum e um receptor **MIMO**, com várias antenas, que consegue cancelar 25 dB do ruído (Tippenhauer e colegas, 2013). Foram 300 pacientes por caso, cada um com pareamento e 10 noites. **Todos os números do modelo são suposições de livro, não medições.**

Sem escudo, o espião ouve o implante a 10 m (96% dos pacotes) e, a 30 m, cerca de metade dos pacotes. Com o escudo ligado:

| Potência do escudo | Espião | Distância | Pareamentos quebrados | Noites lidas |
|---|---|---|---|---|
| −10 dBm | comum | 1 a 30 m | 0 a 0,3% | 0% |
| 0 dBm | comum | 1 a 30 m | 0% | 0% |
| −10 dBm | MIMO | 1 m | 46,0% | 19,3% |
| −10 dBm | MIMO | 3 m | 30,7% | 11,1% |
| −10 dBm | MIMO | 30 m | 14,0% | 2,5% |
| 0 dBm | MIMO | 3 m | 5,3% | 0,3% |
| 10 dBm | MIMO | 3 m | 0,3% | 0% |

O que mais pesa é a perda no corpo, o número mais incerto do modelo (espião a 3 m, escudo a 0 dBm):

| Perda no corpo | Espião MIMO: pareamentos quebrados | Noites lidas | Cancelamento que o Guardian precisa |
|---|---|---|---|
| 10 dB (implante raso) | 59,0% | 34,6% | 47 dB |
| 25 dB (padrão) | 5,0% | 0,3% | 62 dB |
| 35 dB (implante fundo) | 0% | 0% | 72 dB |

O que o Cenário F ensina:

- **A distância quase não importa.** O implante e o Guardian estão perto um do outro e longe do espião, então os dois sinais enfraquecem juntos. Ficar mais longe não ajuda o espião a separar um do outro.
- **O que decide é a margem** entre o ruído do escudo e o sinal do implante. Um receptor comum se afoga em todas as potências testadas. Um espião MIMO recupera boa parte dessa margem.
- **Mais potência fecha a brecha, mas tem preço.** O Guardian precisa continuar ouvindo o implante enquanto faz ruído. Para isso, ele tem que cancelar de 52 a 72 dB do próprio ruído, e isso nunca foi mostrado num aparelho BLE pequeno.
- **O resultado depende do paciente.** Num implante perto da pele, o espião MIMO quebra mais da metade dos pareamentos. Num implante fundo, o escudo funciona bem, mas o Guardian precisa de ainda mais cancelamento.

Em resumo: o modelo físico não diz que o escudo funciona nem que falha. Ele mostra **de que depende**: da potência do escudo, do tipo de receptor do espião, da profundidade do implante e de o Guardian conseguir ouvir enquanto bloqueia. São exatamente as coisas que um teste de bancada precisaria medir. Esse teste ficou fora do escopo deste estudo (seção 9.4).

### Cenário G: o espião consegue acompanhar os pulos de canal?

O Bluetooth de baixa energia não fica numa frequência só. Ele tem 37 **canais** de dados (como estações de rádio vizinhas, cada uma com 2 MHz de largura) e **pula** para outro canal a cada poucos milésimos de segundo. Os dois lados calculam o próximo canal com uma regra pública, o "algoritmo de escolha de canal". O simulador agora usa as duas versões oficiais dessa regra, conferidas com os exemplos que vêm na própria norma do Bluetooth.

O ponto fraco é que **os dados da regra viajam abertos**. No começo de toda conexão, um pacote chamado CONNECT_IND diz, sem nenhuma proteção, tudo o que é preciso para calcular os pulos. Quem ouve esse pacote acompanha a conversa inteira.

Para o ataque "colher agora, decifrar depois", o gravador precisa de pacotes específicos: no pareamento da clínica, as duas chaves públicas e os dois números aleatórios; em cada noite, os dois pacotes do começo que transformam a chave LTK na chave daquela noite, mais pelo menos um pacote de dados. Testamos quatro espiões, todos só escutando:

| Espião | O que faz |
|---|---|
| 1 rádio barato | escuta um dos 3 canais onde a conexão começa e pega o início 1 vez em 3. Se perder, fica num canal, vê a conversa passar algumas vezes, descobre os pulos e passa a acompanhar |
| 3 rádios baratos | um em cada canal de início: sempre pega o começo e acompanha tudo |
| rádio parado | fica num canal só e nunca acompanha |
| rádio largo | grava a faixa inteira de uma vez; os pulos não importam |

Resultados (1.000 pacientes por linha, um pareamento e 10 noites cada, todos os 37 canais em uso):

| Escudo | Espião | Pareamentos quebrados | Noites gravadas | Noites que dá para ler depois |
|---|---|---|---|---|
| desligado | 1 rádio barato | 34,8% | 33,0% | 11,2% |
| desligado | 3 rádios baratos | 100% | 100% | 100% |
| desligado | rádio parado | 0% | 0,5% | 0% |
| desligado | rádio largo | 100% | 100% | 100% |
| ligado | 1 rádio barato | 0,5% | 4,5% | 0% |
| ligado | 3 rádios baratos | 0,9% | 13,2% | 0,1% |
| ligado | rádio parado | 0% | 0% | 0% |
| ligado | rádio largo | 1,5% | 12,9% | 0,2% |

*Com o escudo ligado, o espião é o mais difícil do Cenário F: receptor MIMO que apaga 25 dB do ruído, escudo a 0 dBm, espião a 3 m. Com só 10 canais em uso (quando o Wi-Fi ocupa parte da faixa), os números quase não mudam.*

O que o Cenário G ensina:

- **Pular de canal não protege.** Três rádios baratos, ou um rádio largo, gravam tudo quando o escudo está desligado. Até um rádio barato sozinho pega cerca de um terço.
- **O que importa é o começo da conexão.** As chaves e os números de cada noite vêm nos primeiros pacotes. Um rádio sozinho que perdeu o começo precisa de cerca de 3 segundos para descobrir os pulos, e aí os pacotes importantes já passaram.
- **Os pulos ajudam o Guardian a mirar.** Como o Guardian começa a conexão, ele escolheu os pulos e sabe qual é o próximo canal. Então o escudo só precisa fazer ruído em 2 MHz por vez, e não na faixa inteira. Isso dá a mesma proteção com 37 vezes menos potência total (15,7 dB a menos), o que gasta menos bateria e atrapalha menos o Wi-Fi e os vizinhos.
- **Com o escudo, o espião MIMO quebrou de 1% a 1,5% dos pareamentos,** contra cerca de 5% no Cenário F. A diferença é que aqui a chave pública ocupa 3 pacotes pequenos, e o espião precisa de todos. Se o Bluetooth usar pacotes longos, a chave cabe num pacote só, e o número volta para perto do Cenário F.


## 7.6 Os ataques ativos

Seis ataques foram simulados contra o mesmo paciente. Como não sabemos as regras de permissão do implante real, elas viraram dois parâmetros: **pareamento aberto** (qualquer aparelho pode parear, o pior caso) e **pareamento fechado** (só a clínica pareia).

| Ataque | O que o atacante faz | Funciona? (aberto / fechado) |
|---|---|---|
| Gravador silencioso | Só grava o ar | sempre (só escuta) |
| Pareamento falso | Pareia com o implante usando "Just Works" | 100% / 0% |
| Dreno de bateria | Abre milhares de conexões (2.238 no exemplo, 1,1% de bateria em um dia) | 100% / 100% |
| Comando malicioso | Pareamento falso e depois muda a frequência mínima (50 → 100 bpm no exemplo) | 100% / 0% |
| Replay | Reenvia um comando antigo da clínica | 0% / 0% (a checagem de integridade recusa) |
| Dreno discreto | Poucas conexões por dia (12 a 19), abaixo do limite de 20 das regras | 100% / 100% |

O ponto central: **se um ataque funciona depende só do implante, nunca do Guardian.** O Guardian é somente leitura e não pode fechar o pareamento do implante.

## 7.7 Detecção: regras contra IA

O conjunto de dados tem 50 pacientes sintéticos e 365 dias cada (18.250 dias), com ataques rotulados. Três detectores foram comparados nos mesmos 7.625 dias de teste (pacientes 26 a 50, dias 61 a 365):

- **Regras (estilo MedMon):** seis regras fixas, como "pareamento de aparelho desconhecido" e "20 ou mais conexões num dia". Sem aprendizado.
- **IA do paciente:** aprende o normal de cada pessoa nos primeiros 60 dias e compara cada dia com ele, medindo quantas vezes a variação de costume cada número está longe do valor típico. Está explicada em detalhe na seção 5.6. Reaprende batimento e estimulação nos 14 dias após uma visita à clínica.
- **IA global (Isolation Forest, "floresta de isolamento", um tipo de IA que separa o que é estranho do que é comum):** um modelo único, treinado com os dias normais de outros 25 pacientes.

Porcentagem de dias de ataque com alarme:

| Ataque | Regras | IA do paciente | IA global |
|---|---|---|---|
| Gravador silencioso | 0% | 0% | 0% |
| Pareamento falso | 80,3% | 80,3% | 42,4% |
| Dreno de bateria | 95,2% | 91,9% | 75,8% |
| Comando malicioso | 100% | 100% | 88,2% |
| Replay | 93,8% | 93,8% | 0% |
| Dreno discreto | **0%** | **72,6%** | 54,8% |
| Alarmes falsos por paciente por ano | 0 | 0 | 7,6 |
| Tamanho do modelo | 24 bytes | 96 bytes | 227.680 bytes |

O que isso mostra:

1. **Nos ataques conhecidos, regras simples e IA empatam.** As regras são até um pouco melhores no dreno de bateria.
2. **A IA do paciente ganha quando o ataque é feito para escapar das regras.** O dreno discreto fica abaixo do limite fixo de 20 conexões. As regras pegaram 0%, e a IA do paciente pegou 72,6%.
3. **A IA do paciente cabe num chip pequeno:** 96 bytes. A IA global é 2.000 vezes maior, erra mais e dá alarmes falsos.
4. **Longe do Guardian quase nada é visto.** Quando o ataque acontece fora do alcance do rádio do Guardian, só sobra a telemetria da noite. O comando malicioso ainda aparece (100%, porque o ritmo muda), mas pareamento falso e replay ficam invisíveis.
5. **Os zero alarmes falsos são efeito dos dados sintéticos.** Com batimentos reais, a IA deu cerca de 2 alarmes falsos por paciente por ano (veja "Com batimentos cardíacos reais", logo abaixo).
6. **Onde a IA roda importa para o tempo de resposta.** No Guardian, alarme e escudo chegam na mesma noite em 100% dos ataques pegos. No celular, 86%; na nuvem, 81%, porque dependem de o celular estar perto e com internet (seção 5.7).

### Com batimentos cardíacos reais

Os pacientes do simulador são inventados, e isso podia deixar a IA com cara de melhor do que é. Por isso testamos a IA com **batimentos de pessoas de verdade**. Não achamos dados públicos de pacientes com marca-passo, dia a dia, por meses. Então usamos dados públicos e gratuitos de relógios Fitbit de voluntários comuns:

- **PMData** (Thambawita e colegas, 2020): 16 pessoas na Noruega, cerca de 5 meses (novembro de 2019 a março de 2020), um batimento registrado a cada 5 segundos.
- **Dados Fitbit do Fitabase** (Furberg e colegas, 2016): 15 pessoas, até 6 semanas.

Juntamos os batimentos de cada pessoa em médias por minuto e depois em um resumo por dia: média, mínimo e máximo. Dias com menos de 10 horas de relógio no pulso foram ignorados. Cada paciente do simulador recebeu os dias de uma pessoa real, em ordem. O resto continuou simulado: rádio, bateria, ataques e visitas à clínica. Também aplicamos a regra do marca-passo, que não deixa o coração ficar abaixo do ritmo mínimo programado. Assim, um comando malicioso que sobe esse ritmo continua aparecendo nos batimentos.

**Primeiro teste, só os batimentos.** A IA aprendeu o normal de cada pessoa nos primeiros 60 dias e olhou os dias seguintes, sem nenhum ataque. Então qualquer alarme aqui é falso:

| Limite (quantas vezes a variação de costume) | Alarmes falsos por pessoa por ano |
|---|---|
| 4 vezes | 7,5 |
| 5 vezes | 4,3 |
| 6 vezes (o que a IA usa) | 1,6 |

Treze das 16 pessoas não tiveram nenhum alarme no limite de 6. As outras três tiveram dias inteiros com o coração bem mais rápido que o normal delas, por exemplo no dia 1º de janeiro. Não sabemos o motivo de cada um (festa, doença, estresse), porque os dados não dizem.

**Segundo teste, completo.** Usamos as mesmas 80 pessoas simuladas com batimentos inventados e depois com batimentos reais, dos 10 voluntários do PMData que tinham pelo menos 137 dias de dados:

| | Regras, inventado | IA, inventado | Regras, real | IA, real |
|---|---|---|---|---|
| Alarmes falsos por paciente por ano | 0 | 0 | 0 | 1,9 |
| Pareamento falso | 86,2% | 86,2% | 86,2% | 86,2% |
| Dreno de bateria | 96,2% | 88,5% | 96,2% | 88,5% |
| Comando malicioso | 100% | 100% | 100% | 100% |
| Replay | 97,1% | 97,1% | 97,1% | 97,1% |
| Dreno discreto | 0% | 69,0% | 0% | 69,0% |

O que isso mostra:

1. **Com batimentos reais aparecem alarmes falsos que os inventados não davam:** cerca de 2 por paciente por ano. A variação comum do dia a dia é parecida nos dois casos (3 a 4 batimentos por minuto). O que faltava nos dados inventados eram os dias raros e fora do comum.
2. **A IA continua pegando os ataques do mesmo jeito.** Os ataques aparecem no rádio e no ritmo programado do marca-passo, e não no batimento natural.
3. **As regras fixas não são afetadas,** porque não olham os batimentos.
4. **Dois alarmes falsos por ano parecem aceitáveis,** já que cada um só avisa e liga o escudo por pouco tempo. Mas é um custo real, e quem for usar o Guardian precisa saber disso. Baixar o limite para pegar mais ataques aumentaria os alarmes falsos.

*Limites: os voluntários não têm marca-passo, o relógio de pulso mede com mais erro que um implante e 16 pessoas é pouca gente.*

## 7.8 A tabela final

Cada coluna soma uma camada de proteção à coluna anterior. Escudo assumido em 90%.

| Ameaça | Hoje | Guardian só com cripto | + escudo | + IA |
|---|---|---|---|---|
| Gravador quântico silencioso (rádio) | 100% das noites lidas | 100% das noites lidas | 0% das noites lidas (1,2% dos pareamentos quebrados); espião em posição fixa: 10,2% | igual (não é visto) |
| Envios do celular gravados | expostos (suposição: os apps usam a criptografia comum da internet, que o computador quântico quebraria) | 0% abertos | 0% abertos | 0% abertos |
| Pareamento falso | não visto | não visto | não visto | visto em 80,3% |
| Dreno de bateria | não visto | não visto | não visto | visto em 91,9% |
| Comando malicioso | não visto | não visto | não visto | visto em 100% |
| Replay | não visto | não visto | não visto | visto em 93,8% |
| Dreno discreto | não visto | não visto | não visto | visto em 72,6% (regras: 0%) |

**E as duas hipóteses do capítulo 4?** O resultado do simulador é o mesmo nas duas, porque o protocolo de rádio é o mesmo: o aperto de mão continua sendo ECDH, esteja ele no firmware (hipótese A) ou no hardware (hipótese B). O que muda é o papel do Guardian. Na hipótese A, ele protege enquanto uma atualização de firmware não for provada segura. Na hipótese B, ele é a única proteção possível até a troca do implante.

## 7.9 Como repetir os resultados

```bash
pip install -r requirements.txt
python scripts/run_scenarios.py          # cenários A a G (seções 7.3 a 7.5)
python scripts/trace_guardian_night.py   # uma noite do Guardian, passo a passo
python scripts/trace_radio_night.py      # escudo físico, pacote a pacote (Cenário F)
python scripts/trace_hopping.py          # uma conexão: pulos de canal e os quatro espiões (Cenário G)
python scripts/trace_attacks.py          # os seis ataques (seção 7.6)
python scripts/run_detection.py          # regras contra IA (seção 7.7)
python scripts/compare_ai_placement.py   # onde a IA roda: Guardian, celular ou nuvem (seção 5.7)
python scripts/test_real_heart.py --daily examples/real_heart_daily_pmdata.csv --baseline 60 --min-test-days 75   # a IA com batimentos reais (seção 7.7)
python scripts/final_table.py            # a tabela final (seção 7.8)
```

Os bytes das chaves mudam a cada rodada, porque são aleatórios. O Cenário C também usa um paciente aleatório, então o número de episódios de arritmia muda. As porcentagens dos cenários D, E, F e G e da detecção usam sementes fixas e se repetem.

## Fontes deste capítulo

- Repositório LatticeHeart (simulador deste estudo).
- NIST FIPS 203 (2024). *Module-Lattice-Based Key-Encapsulation Mechanism Standard* (ML-KEM).
- Bluetooth SIG. *Bluetooth Core Specification*, Vol. 3, Part H (Security Manager Protocol).
- Zhang, M.; Raghunathan, A.; Jha, N. K. (2013). *MedMon: Securing Medical Devices Through Wireless Monitoring and Anomaly Detection*. IEEE Transactions on Biomedical Circuits and Systems.
- Liu, F. T.; Ting, K. M.; Zhou, Z.-H. (2008). *Isolation Forest*. IEEE ICDM.
- Gollakota, S. et al. (2011). *They Can Hear Your Heartbeats: Non-Invasive Security for Implantable Medical Devices*. ACM SIGCOMM.
- Tippenhauer, N. O. et al. (2013). *On Limitations of Friendly Jamming for Confidentiality*. IEEE S&P.

# 8. Limitações

Todo estudo tem limites. Estes são os deste, explicados de forma direta.

## 8.1 A conversa entre o implante e o Guardian continua com o método antigo

O Guardian não muda o implante. Entre os dois, a conversa continua usando o ECDH, o método que um computador quântico quebraria. O escudo de rádio diminui a chance de alguém gravar essa conversa, mas não muda a matemática. Se o pareamento for gravado uma única vez, todas as noites seguintes ficam expostas (Cenário C).

## 8.2 O escudo é a parte mais fraca do modelo

- **Nos cenários D e E, a força do escudo é um chute.** Um único número ("efetividade") resume distância, antenas e potência. Não sabemos quanto um escudo real consegue.
- **A posição do espião muda tudo.** Com o mesmo escudo de 90%, o resultado vai de 1,2% a 9,2% dos pareamentos quebrados, conforme o espião (Cenário E). Contra um espião bem posicionado, o escudo precisa chegar perto de 100%.
- **O modelo de rádio do Cenário F também é simples.** Ele leva em conta distância, perda de sinal no corpo e variações naturais do sinal, mas todos os números vêm de livros, não de medições. Não simulamos o corpo de verdade nem antenas reais. A perda de sinal no corpo, o número mais incerto, muda o resultado de 0% a 59% dos pareamentos quebrados.
- **Um espião com várias antenas** consegue apagar parte do ruído do escudo (Tippenhauer e colegas, 2013). No Cenário F, um espião assim passou de 0% para até 46% dos pareamentos quebrados quando o escudo era fraco.
- **Ouvir enquanto faz ruído** nunca foi feito num aparelho Bluetooth pequeno. Pelo Cenário F, o Guardian precisaria apagar de 52 a 72 dB do próprio ruído, ou seja, deixá-lo de 100 mil a 10 milhões de vezes mais fraco dentro dele mesmo.
- **Pular de canal não esconde nada.** Os dados dos pulos viajam abertos no começo de cada conexão. Três rádios baratos gravam tudo quando o escudo está desligado (Cenário G). O Cenário G também simplifica: um pacote por lado a cada pulo, pacotes curtos e espião ao alcance durante a conexão inteira.
- **O escudo só cobre as conversas que o Guardian começa.** Se outro aparelho falar com o implante, o escudo só liga se a IA perceber.

## 8.3 Ataques ativos não são impedidos

O Guardian só lê, nunca manda comandos. Se o implante aceita pareamento de qualquer aparelho, um aparelho falso consegue parear e mandar comandos, com ou sem Guardian. A IA só avisa e liga o escudo.

## 8.4 Os dados são inventados

O paciente, os ataques e o "dia a dia normal" foram inventados por nós no simulador. Por isso os ataques ficam fáceis de separar dos dias normais, e o resultado de zero alarmes falsos não vale para o mundo real. Uma IA que vai bem aqui só mostrou que aprendeu o **nosso** modelo, não pacientes de verdade.

Em parte, já testamos isso: com batimentos reais de 16 voluntários usando relógio Fitbit (seção 7.7), a IA deu cerca de 2 alarmes falsos por pessoa por ano, em vez de zero. Mas esses voluntários não têm marca-passo, e o rádio, a bateria e os ataques continuam inventados.

## 8.5 Simplificações no Bluetooth

Algumas contas internas do Bluetooth (as que criam as chaves a partir do segredo combinado) foram trocadas por uma conta parecida e mais simples (HKDF). A ordem das mensagens, os tamanhos e o que vai aberto pelo ar seguem a especificação oficial. O formato dos dados do implante é nosso, não de um fabricante. O uso do ML-KEM entre o Guardian e o hospital é uma proposta nossa, não faz parte do padrão Bluetooth.

## 8.6 Falta de dados dos fabricantes

Não sabemos onde roda a criptografia dentro do implante (capítulo 4), se ele aceita pareamento de qualquer aparelho, quantos aparelhos ele guarda pareados, nem se um aparelho pareado consegue mandar comandos. No simulador, cada uma dessas dúvidas virou uma opção que pode ser ligada ou desligada.

## 8.7 Outras limitações

- **Só vale para implantes com Bluetooth.** Implantes que usam a faixa de rádio MICS têm outros riscos.
- **Ninguém sabe quando o computador quântico vai chegar.** As estimativas variam bastante.
- **O próprio Guardian pode ser atacado,** e ele guarda a chave do implante. Ver o [capítulo 6](#6-modelo-de-ameaças-do-guardian-e-se-atacarem-o-próprio-guardião).
- **Bloquear sinais de rádio é proibido no Brasil, com exceções só para órgãos públicos.** Ver o [Aviso](#aviso).

# 9. Conclusão: o que fizemos e o que ficou de fora

## 9.1 O escopo final: um estudo de criptografia

Este trabalho é **um estudo**, com foco na **criptografia** (encriptação) dos marca-passos com Bluetooth diante do computador quântico. Ele não é o projeto de um produto.

Em 25/12/2026, decidimos encerrar o trabalho aqui. Construir o Guardian de verdade, testar o escudo com rádios reais e levar a ideia a fabricantes e reguladores são outros projetos, bem maiores, que precisariam de equipe, laboratório, autorizações e dinheiro. Eles ficam registrados abaixo como **fora do escopo**, para que fique claro o que este estudo mostra e o que ele não mostra.

## 9.2 O que fizemos

1. **Achamos o elo fraco.** No pareamento Bluetooth, o implante e o leitor combinam a chave com o ECDH P-256, que um computador quântico quebraria. O AES-128, que embaralha os dados depois, continua seguro (capítulo 2).
2. **Mostramos por que o problema já existe hoje.** Pelo ataque "colher agora, decifrar depois", alguém pode gravar a conversa agora e decifrar no futuro. Como o implante usa a mesma chave (LTK) por anos, uma única gravação do pareamento abre anos de dados (capítulos 2 e 7, Cenário C).
3. **Levantamos o que se sabe e o que não se sabe** sobre os fabricantes: quais implantes usam Bluetooth e onde a criptografia deve rodar dentro do chip. Como os fabricantes não publicam isso, trabalhamos com duas hipóteses bem fundamentadas (capítulo 4).
4. **Explicamos a janela de risco de 5 a 8 anos:** os implantes colocados antes da chegada do computador quântico ainda funcionam por alguns anos depois dela, até a troca do gerador (capítulo 4).
5. **Propusemos o Guardian Device:** um aparelho externo, temporário e somente de leitura, que fala com o implante do jeito antigo e manda os dados ao hospital com criptografia pós-quântica (ML-KEM). Ele também tem um escudo de rádio e uma IA simples, que roda no próprio Guardian (capítulo 5).
6. **Mapeamos como o próprio Guardian poderia ser atacado** e quais regras de projeto diminuem o estrago (capítulo 6).
7. **Construímos o simulador LatticeHeart,** em Python, com criptografia real e 145 testes automáticos. O código está neste repositório (capítulo 3).
8. **Testamos a proposta no simulador,** em sete cenários (A a G), com ataques que só escutam e ataques que agem, e comparamos regras simples com a IA. Também testamos a IA com batimentos cardíacos de pessoas reais (capítulo 7).
9. **Respondemos a pergunta de pesquisa** (seção 9.3).

## 9.3 A resposta

A pergunta era: **dá para proteger quem já tem o implante usando um aparelho externo, ou o trecho sem fio entre o implante e o Guardian deixa isso impossível?**

A resposta, no simulador, é **sim, em grande parte, mas não completamente**:

- **O caminho até o hospital fica protegido.** Com ML-KEM, o computador quântico não abre nada nesse trecho.
- **O trecho entre o implante e o Guardian continua com o método antigo (ECDH).** A criptografia sozinha não resolve esse trecho. Só o escudo de rádio pode dificultar a gravação, e o quanto ele ajuda depende de suposições que não medimos.
- **Ataques ativos são percebidos, mas não impedidos.** O Guardian só lê e não muda as regras do implante.
- **Um gravador silencioso não é detectado por nada.**

O resultado vale nas duas hipóteses do capítulo 4. A solução definitiva continua sendo trocar o implante por um modelo com criptografia pós-quântica de fábrica. O Guardian é uma ponte até lá.

## 9.4 O que ficou de fora, e por quê

| O que ficou de fora | Por quê | O que isso significa para os resultados |
|---|---|---|
| **Construir o Guardian de verdade** (aparelho físico) | Foge do foco, que é a criptografia. Exigiria engenharia de hardware, testes clínicos e aprovação da Anvisa. | O Guardian existe só como proposta e no simulador. |
| **Testar o escudo com rádios reais** (teste de bancada) | Foge do foco. Além disso, a regra da Anatel proíbe ter e usar bloqueadores de sinal, sem exceção para pesquisa (ver o Aviso). Um plano do teste foi escrito em 24/12/2026, mas nada foi comprado, ligado ou enviado. | A força do escudo continua sendo uma **suposição**. É o ponto mais fraco do estudo. |
| **Consultar a Anatel** | O teste de bancada não será feito, então a consulta não é necessária. A pergunta ficou redigida no plano, sem envio. | A leitura da lei é nossa, não um parecer jurídico. |
| **Perguntar aos fabricantes** | É muito improvável que respondam (seção 4.6). | Onde a criptografia roda continua sendo hipótese. |
| **Testar com dados de pacientes com marca-passo** | Não achamos dados públicos desses pacientes. | A IA foi testada com pacientes inventados e com voluntários usando relógio Fitbit, não com pacientes reais. |
| **Medir a perda de sinal no corpo e um modelo real de antenas** | Exigiria laboratório especializado. | Os números de rádio vêm de livros, e a perda no corpo muda muito o resultado (capítulo 8). |
| **Interface visual e API para o simulador** | Ficou para quando um colega quiser fazer o front-end. | Não afeta os resultados. O simulador roda pela linha de comando. |
| **Validar o simulador com um cardiologista** | Fora do alcance deste estudo. | O formato dos dados do implante é nosso, não de um fabricante. |

## 9.5 Se alguém quiser continuar

Estes são os caminhos que mais mudariam o resultado, em ordem de importância. Eles não fazem parte deste estudo.

1. **Medir um escudo de verdade,** num laboratório autorizado e dentro da lei, para trocar a principal suposição do modelo por uma medição.
2. **Testar a IA com dados reais de marca-passos,** em parceria com um hospital ou fabricante.
3. **Responder as perguntas que só os fabricantes podem responder:**
   - O implante aceita pareamento de qualquer aparelho, ou só na clínica?
   - Um aparelho pareado pode programar o implante?
   - O implante consegue esquecer um pareamento antigo?
   - O aperto de mão (ECDH) pode ser atualizado por firmware (hipótese A)?
4. **Estudar a parte legal e médica:** o que a Anatel e a Anvisa exigiriam de um aparelho como o Guardian.

# 10. Referências

AGÊNCIA NACIONAL DE TELECOMUNICAÇÕES (Brasil). **Resolução nº 760, de 6 de fevereiro de 2023**. Dispõe sobre bloqueadores de sinais de radiocomunicações. Brasília: Anatel, 2023. Disponível em: https://www.normasbrasil.com.br/norma/resolucao-760-2023_442215.html. Acesso em: 22 dez. 2026.

BABBUSH, R.; NEVEN, H. **Safeguarding cryptocurrency by disclosing quantum vulnerabilities responsibly**. Google Research Blog, 2026. Disponível em: https://research.google/blog/safeguarding-cryptocurrency-by-disclosing-quantum-vulnerabilities-responsibly/. Acesso em: 22 dez. 2026.

BLUETOOTH SPECIAL INTEREST GROUP. **Bluetooth Core Specification**. Vol. 3, Part H: Security Manager Specification. Kirkland: Bluetooth SIG. Disponível em: https://www.bluetooth.com/specifications/specs/. Acesso em: 22 dez. 2026.

BLUETOOTH SPECIAL INTEREST GROUP. **Bluetooth Core Specification**. Vol. 6, Part B: Link Layer Specification (seção 4.5.8, algoritmos de escolha de canal #1 e #2) e Part C: Sample Data. Kirkland: Bluetooth SIG. Disponível em: https://www.bluetooth.com/specifications/specs/. Acesso em: 24 dez. 2026.

BOUR, G.; MOE, M. E. G.; BORGAONKAR, R. Experimental security analysis of connected pacemakers. *In*: INTERNATIONAL JOINT CONFERENCE ON BIOMEDICAL ENGINEERING SYSTEMS AND TECHNOLOGIES (BIOSTEC), 15., 2022. **Proceedings** [...]. Volume 1: BIODEVICES. Setúbal: SciTePress, 2022. p. 35-45. DOI: 10.5220/0010816900003123.

CAIN, M.; XU, Q.; KING, R.; PICARD, L. R. B.; LEVINE, H.; ENDRES, M.; PRESKILL, J.; HUANG, H.-Y.; BLUVSTEIN, D. Shor's algorithm is possible with as few as 10,000 reconfigurable atomic qubits. **arXiv**, 2603.28627, 30 mar. 2026. Disponível em: https://arxiv.org/abs/2603.28627. Acesso em: 22 dez. 2026.

CYBERSECURITY AND INFRASTRUCTURE SECURITY AGENCY (Estados Unidos). **ICSMA-17-241-01**: Abbott Laboratories' Accent/Anthem, Accent MRI, Assurity/Allure, and Assurity MRI pacemaker vulnerabilities. Washington, DC: CISA, 2017. Disponível em: https://www.cisa.gov/news-events/ics-medical-advisories/icsma-17-241-01. Acesso em: 22 dez. 2026.

CYBERSECURITY AND INFRASTRUCTURE SECURITY AGENCY (Estados Unidos). **ICSMA-19-080-01**: Medtronic Conexus radio frequency telemetry protocol. Washington, DC: CISA, 2019. Disponível em: https://www.cisa.gov/news-events/ics-medical-advisories/icsma-19-080-01. Acesso em: 22 dez. 2026.

DENNING, T.; FU, K.; KOHNO, T. Absence makes the heart grow fonder: new directions for implantable medical device security. *In*: USENIX WORKSHOP ON HOT TOPICS IN SECURITY (HotSec), 3., 2008, San Jose. **Proceedings** [...]. Berkeley: USENIX, 2008. Disponível em: https://www.usenix.org/conference/hotsec-08/absence-makes-heart-grow-fonder-new-directions-implantable-medical-device. Acesso em: 22 dez. 2026.

FOOD AND DRUG ADMINISTRATION (Estados Unidos). **Cybersecurity in medical devices**: quality system considerations and content of premarket submissions. Silver Spring: FDA, 2025. Disponível em: https://www.fda.gov/medical-devices/digital-health-center-excellence/cybersecurity-medical-devices-frequently-asked-questions-faqs. Acesso em: 22 dez. 2026.

FURBERG, R.; BRINTON, J.; KEATING, M.; ORTIZ, A. **Crowd-sourced Fitbit datasets 03.12.2016-05.12.2016**. [S. l.]: Zenodo, 2016. Conjunto de dados. DOI: 10.5281/zenodo.53894.

GOLLAKOTA, S.; HASSANIEH, H.; RANSFORD, B.; KATABI, D.; FU, K. They can hear your heartbeats: non-invasive security for implantable medical devices. *In*: ACM SIGCOMM CONFERENCE, 2011, Toronto. **Proceedings** [...]. New York: ACM, 2011. p. 2-13.

HALPERIN, D.; HEYDT-BENJAMIN, T. S.; RANSFORD, B.; CLARK, S. S.; DEFEND, B.; MORGAN, W.; FU, K.; KOHNO, T.; MAISEL, W. H. Pacemakers and implantable cardiac defibrillators: software radio attacks and zero-power defenses. *In*: IEEE SYMPOSIUM ON SECURITY AND PRIVACY, 2008, Oakland. **Proceedings** [...]. Los Alamitos: IEEE, 2008. p. 129-142. DOI: 10.1109/SP.2008.31.

KATZ, D.; AKIYAMA, T. Pacemaker longevity: the world's longest-lasting VVI pacemaker. **Annals of Noninvasive Electrocardiology**, v. 12, n. 3, p. 223-226, 2007. DOI: 10.1111/j.1542-474X.2007.00165.x. Disponível em: https://pmc.ncbi.nlm.nih.gov/articles/PMC6931941. Acesso em: 22 dez. 2026.

LATTICEHEART. **Simulador de pareamento BLE de marca-passos contra um atacante quântico futuro**. Repositório de código, 2026.

LIU, F. T.; TING, K. M.; ZHOU, Z.-H. Isolation forest. *In*: IEEE INTERNATIONAL CONFERENCE ON DATA MINING (ICDM), 8., 2008, Pisa. **Proceedings** [...]. Los Alamitos: IEEE, 2008. p. 413-422. DOI: 10.1109/ICDM.2008.17.

MEDTRONIC. **SweynTooth vulnerabilities**. Security bulletin. Minneapolis: Medtronic, 4 mar. 2020. Disponível em: https://www.medtronic.com/en-us/e/product-security/security-bulletins/medtronic-security-alert-sweyntooth.html. Acesso em: 22 dez. 2026.

MEDTRONIC, INC. **Establishing a secure communication link**. Titular: Medtronic, Inc. US 12.088.634. Depósito: 5 dez. 2022. Concessão: 10 set. 2024. Disponível em: https://patents.justia.com/patent/12088634. Acesso em: 22 dez. 2026.

MIT NEWS. **New chip can protect wireless biomedical devices from quantum attacks**. Cambridge: Massachusetts Institute of Technology, 23 abr. 2026. Disponível em: https://news.mit.edu/2026/new-chip-can-protect-wireless-biomedical-devices-from-quantum-attacks-0423. Acesso em: 22 dez. 2026.

MOSCA, M.; PIANI, M. **Quantum threat timeline report**. 7. ed. Toronto: Global Risk Institute; evolutionQ, 2026.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (Estados Unidos). **FIPS 203**: module-lattice-based key-encapsulation mechanism standard. Gaithersburg: NIST, 2024. DOI: 10.6028/NIST.FIPS.203.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (Estados Unidos). **FIPS 204**: module-lattice-based digital signature standard. Gaithersburg: NIST, 2024. DOI: 10.6028/NIST.FIPS.204.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (Estados Unidos). **NIST IR 8547**: transition to post-quantum cryptography standards. Versão final. Gaithersburg: NIST, 2026.

NATIONAL SECURITY AGENCY (Estados Unidos). **Commercial National Security Algorithm Suite 2.0 (CNSA 2.0)**. Fort Meade: NSA, 2022.

NORDIC SEMICONDUCTOR. **nRF52805 System-on-Chip**: página do produto. Trondheim: Nordic Semiconductor, [s.d.]. Disponível em: https://www.nordicsemi.com/Products/nRF52805. Acesso em: 23 dez. 2026.

NORDIC SEMICONDUCTOR. **nRF52840 System on Chip**: página do produto. Trondheim: Nordic Semiconductor, [s.d.]. Disponível em: https://www.nordicsemi.com/Products/nRF52840. Acesso em: 23 dez. 2026.

QUTECH. **What do new quantum resource estimates mean for encryption?** Delft: QuTech, 9 abr. 2026. Disponível em: https://qutech.nl/2026/04/09/expert-commentary-what-do-new-quantum-resource-estimates-mean-for-encryption/. Acesso em: 22 dez. 2026.

SORBER, J.; SHIN, M.; PETERSON, R.; CORNELIUS, C.; MARE, S.; PRASAD, A.; MAROIS, Z.; SMITHAYER, E.; KOTZ, D. An amulet for trustworthy wearable mHealth. *In*: WORKSHOP ON MOBILE COMPUTING SYSTEMS AND APPLICATIONS (HotMobile), 13., 2012, San Diego. **Proceedings** [...]. New York: ACM, 2012. DOI: 10.1145/2162081.2162092. Disponível em: https://cs.dartmouth.edu/dfk/research/sorber-amulet/index.html. Acesso em: 22 dez. 2026.

THE QUANTUM INSIDER. **U.S. restricts exports of critical quantum computing technologies**. 14 dez. 2026. Disponível em: https://thequantuminsider.com/2026/12/14/u-s-restricts-exports-of-critical-quantum-computing-technologies/. Acesso em: 22 dez. 2026.

THAMBAWITA, V. *et al.* PMData: a sports logging dataset. *In*: ACM MULTIMEDIA SYSTEMS CONFERENCE (MMSys), 11., 2020, Istambul. **Proceedings** [...]. New York: ACM, 2020. p. 231-236. DOI: 10.1145/3339825.3394926. Dados em: https://datasets.simula.no/pmdata/. Acesso em: 24 dez. 2026.

TIPPENHAUER, N. O.; MALISA, L.; RANGANATHAN, A.; CAPKUN, S. On limitations of friendly jamming for confidentiality. *In*: IEEE SYMPOSIUM ON SECURITY AND PRIVACY, 2013, Berkeley. **Proceedings** [...]. Los Alamitos: IEEE, 2013. p. 160-173. DOI: 10.1109/SP.2013.21. Disponível em: https://publications.cispa.saarland/2684. Acesso em: 22 dez. 2026.

XU, F.; QIN, Z.; TAN, C. C.; WANG, B.; LI, Q. IMDGuard: securing implantable medical devices with the external wearable guardian. *In*: IEEE INFOCOM, 2011, Shanghai. **Proceedings** [...]. Los Alamitos: IEEE, 2011. p. 1862-1870. DOI: 10.1109/INFCOM.2011.5934987.

ZHANG, M.; RAGHUNATHAN, A.; JHA, N. K. MedMon: securing medical devices through wireless monitoring and anomaly detection. **IEEE Transactions on Biomedical Circuits and Systems**, v. 7, n. 6, p. 871-881, dez. 2013. DOI: 10.1109/TBCAS.2013.2245664.

---

## Notas para a próxima revisão

*Atualizado em 22/12/2026: páginas e DOI conferidos e completados para Bour, Halperin, Gollakota, Katz, Liu, Tippenhauer, Xu e Zhang. O artigo de Bour et al. saiu na BIOSTEC 2022 (BIODEVICES), e não na ICISSP. O preprint antes chamado de "Oratomic" é de Cain et al. (2026). A patente e o boletim SweynTooth agora têm título e link oficiais.*

- Denning et al. (HotSec 2008): os artigos desse workshop saíram só online, sem numeração de páginas, então a referência fica sem páginas mesmo.
- Sorber et al. (HotMobile 2012): a lista de autores foi corrigida (Marois e Smithayer, não "Marsh") e o DOI foi acrescentado. O número do artigo nos anais da ACM não pôde ser conferido: o site da ACM e o de Dartmouth não abriram.
- O survey de 2024 sobre pareamento Bluetooth em marca-passos, citado na proposta inicial, ficou de fora porque não localizamos a referência completa.

# Aviso

Este é um **estudo acadêmico de criptografia e segurança**. O Guardian Device é uma **proposta de pesquisa**, testada em simulador. Ele **não é um produto**, não foi construído e não deve ser usado em pacientes. Construir o aparelho ficou fora do escopo deste estudo (capítulo 9).

## Sobre o escudo de rádio (jamming)

- Aparelhos que bloqueiam sinais de rádio são **restritos por lei**. No Brasil, a [Resolução Anatel nº 760, de 2023](https://informacoes.anatel.gov.br/legislacao/resolucoes/2023/1842-resolucao-760) proíbe vender, ter e usar bloqueadores de sinal. As exceções são para órgãos públicos, em casos como presídios, segurança pública e defesa. Pessoas físicas e empresas privadas não podem ser autorizadas, e não achamos exceção para pesquisa. Nos EUA, a FCC proíbe a venda e o uso por pessoas comuns.
- Na nossa leitura, um escudo como o do Guardian **não poderia ser autorizado pela regra atual**. Para um paciente usar, a própria regra teria que mudar, aqui e provavelmente em outros países. Nenhum pedido ou consulta foi feito à Anatel.
- **O que não conseguimos conferir:** a Resolução Anatel nº 792, de outubro de 2026, mudou várias normas, e não conseguimos ler o texto dela. Em 24/12/2026, a página da Anatel ainda mostrava a proibição. Esta é uma leitura nossa, não um parecer jurídico.

## Sobre o Guardian como aparelho médico

- Um aparelho que se conecta a um marca-passo seria um **aparelho médico** e precisaria de aprovação da **Anvisa** no Brasil (e da FDA nos EUA), além de testes clínicos e da participação do fabricante do implante.

## Sobre ética

- O estudo é **defensivo**: o objetivo é proteger pacientes. Nenhum teste foi feito em implantes reais ou em pessoas. Os ataques descritos aparecem só no nível necessário para explicar as defesas.
