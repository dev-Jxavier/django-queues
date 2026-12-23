# Tutorial: Sistema de Filas em Django, passo a passo

Vamos construir um sistema de senhas com **Totem** (*kiosk*), **Painel** (*display*) e **Guichê** (*counter*), usando só Django: backend + HTML renderizado no servidor (SSR). Sem login, sem JavaScript, sem CSS caprichado.

Este não é um documento com tudo pronto. É um **tutorial**: o sistema cresce aos poucos, e cada peça só aparece quando um problema concreto pede por ela. Em cada passo você vai ver:

- **o que** vamos fazer;
- **por que agora** (e não antes ou depois);
- **o código**;
- **as decisões** tomadas e as alternativas descartadas;
- um **✅ checkpoint** para conferir que funcionou.

> Todo o caminho deste tutorial foi executado do zero em Django 6.1: cada migration intermediária, cada teste que deveria falhar (e falha) e o resultado final com 10 testes passando. Se algo quebrar ao seguir, a diferença está no que foi digitado, não no roteiro.

---

## Sumário

**Parte I: Antes do código**
1. [O que vamos construir](#1-o-que-vamos-construir)
2. [A arquitetura MVC e como o Django a interpreta](#2-a-arquitetura-mvc-e-como-o-django-a-interpreta)
3. [O roteiro: em que ordem construir e por quê](#3-o-roteiro-em-que-ordem-construir-e-por-quê)

**Parte II: Construindo**
- [Passo 0: Preparar o terreno](#passo-0-preparar-o-terreno)
- [Passo 1: Primeira página (URL → View → Template)](#passo-1-primeira-página-url--view--template)
- **Fatia 1: Totem**
  - [Passo 2: O primeiro model (`Ticket`)](#passo-2-o-primeiro-model-ticket)
  - [Passo 3: Enxergando os dados com o Admin](#passo-3-enxergando-os-dados-com-o-admin)
  - [Passo 4: Primeira regra: numeração sequencial](#passo-4-primeira-regra-numeração-sequencial)
  - [Passo 5: Segunda regra: recomeçar todo dia](#passo-5-segunda-regra-recomeçar-todo-dia)
  - [Passo 6: Dois totens ao mesmo tempo](#passo-6-dois-totens-ao-mesmo-tempo)
  - [Passo 7: A tela do totem](#passo-7-a-tela-do-totem)
- **Fatia 2: Guichê**
  - [Passo 8: O model `Counter` e a ligação com `Ticket`](#passo-8-o-model-counter-e-a-ligação-com-ticket)
  - [Passo 9: Guichês no Admin e na Home](#passo-9-guichês-no-admin-e-na-home)
  - [Passo 10: Consultas com nome de negócio](#passo-10-consultas-com-nome-de-negócio)
  - [Passo 11: A regra principal: chamar a próxima senha](#passo-11-a-regra-principal-chamar-a-próxima-senha)
  - [Passo 12: A tela do guichê](#passo-12-a-tela-do-guichê)
- **Fatia 3: Painel**
  - [Passo 13: O painel](#passo-13-o-painel)
- [Passo 14: Fechamento](#passo-14-fechamento)

**Parte III: Referência**
- [Fluxos completos](#fluxos-completos)
- [Armadilhas comuns](#armadilhas-comuns)
- [Ideias para depois](#ideias-para-depois)
- [Apêndice: código final](#apêndice-código-final)
- [Comandos, glossário e documentação](#comandos-glossário-e-documentação)

---

# Parte I: Antes do código

## 1. O que vamos construir

### Totem (`/kiosk/`)
- Dois botões: **Normal** e **Preferencial**.
- O clique emite uma senha com prefixo e número sequencial: `N001`, `N002`... e `P001`, `P002`...
- Cada tipo tem sua própria sequência, e a numeração **recomeça do 1 todo dia**.
- Depois de emitir, mostra "Sua senha é **P004**" e volta sozinho para o totem em 5 segundos.

### Guichê (`/counter/<id>/`)
- Cada guichê está **aberto** ou **fechado**.
- **Aberto** → dois botões:
  - **Chamar próxima**: finaliza a senha em atendimento (se houver) e chama a próxima.
  - **Sair do guichê**: finaliza a senha em atendimento e fecha o guichê. Ele para de chamar senhas.
- **Fechado** → um botão: **Entrar no guichê**.
- **Prioridade:** preferencial primeiro. Sem preferencial esperando, vem a normal mais antiga.

### Painel (`/display/`)
- A **última senha chamada**, em destaque, com o guichê.
- A lista das **5 chamadas anteriores**.
- Recarrega sozinho a cada 3 segundos.

### Decisões de produto (e por quê)

| Situação | Decisão | Motivo |
|---|---|---|
| "Chamar próxima" com alguém sendo atendido | A atual vira **atendida** | Um guichê atende uma pessoa por vez. Chamar a próxima implica que a anterior acabou. |
| Atendente sai com alguém sendo atendido | A atual vira **atendida** | É o caso mais comum. Devolver à fila fica como exercício. |
| Guichê fechado tenta chamar | Nada acontece e aparece um aviso | A regra fica no **model**, não só no botão escondido. |
| Fila vazia | Nada acontece e aparece um aviso | — |
| Muitas preferenciais | Preferencial **sempre** primeiro | É a regra mais simples. Alternar (2 P : 1 N) fica como exercício. |

**Fora do escopo:** login (exceto o do `/admin/`, que já vem pronto), CSS, JavaScript, WebSockets e APIs.

---

## 2. A arquitetura MVC e como o Django a interpreta

### 2.1 O problema que o MVC resolve

Imagine a tela do painel escrita sem nenhuma organização, tudo numa função só:

```python
# ❌ Tudo misturado: SQL, regra e HTML no mesmo lugar
def painel(request):
    rows = db.execute("SELECT kind, number, counter_id FROM ticket "
                      "WHERE called_at IS NOT NULL ORDER BY called_at DESC LIMIT 6")
    html = "<html><body>"
    for i, (kind, number, counter_id) in enumerate(rows):
        code = f"{kind}{number:03d}"
        counter = db.execute(f"SELECT name FROM counter WHERE id = {counter_id}").fetchone()
        tag = "h1" if i == 0 else "li"
        html += f"<{tag}>{code} - {counter[0]}</{tag}>"
    return HttpResponse(html + "</body></html>")
```

Funciona, mas tem quatro problemas:
- **O formato da senha (`P004`) está preso aqui.** O totem e o guichê vão precisar dele e vão copiar e colar.
- **Mudar o visual exige mexer na consulta**, e mudar a consulta exige mexer no HTML.
- **Não dá para testar a regra sem gerar HTML.**
- **Tem um bug de segurança escondido** (SQL concatenado com f-string) e um de performance (uma consulta por linha).

O **MVC** (*Model–View–Controller*) é a resposta clássica a isso. Ele surgiu no Smalltalk, no fim dos anos 70, com uma ideia simples: **separar o código por motivo de mudança**.

### 2.2 As três peças

```
                ┌───────────────────────────────┐
   entrada ───► │ CONTROLLER                    │
 (clique, URL)  │ "o que o usuário pediu?"      │
                │ coordena, não decide regras   │
                └───────┬─────────────┬─────────┘
                        │ pede        │ escolhe e
                        │ dados/ação  │ entrega dados
                        ▼             ▼
        ┌──────────────────────┐   ┌──────────────────────┐
        │ MODEL                │   │ VIEW                 │
        │ dados + regras       │   │ apresentação         │
        │ "como o negócio      │   │ "como mostrar isso?" │
        │  funciona"           │   │                      │
        └──────────────────────┘   └──────────┬───────────┘
                                              │
                                              ▼
                                          saída (tela)
```

| Peça | Responsabilidade | Muda quando... | No nosso sistema |
|---|---|---|---|
| **Model** | Dados e regras de negócio | ...a **regra** muda ("preferencial agora alterna com normal") | `Ticket`, `Counter`, `call_next()` |
| **View** | Apresentação | ...o **visual** muda ("senha em vermelho, maior") | O HTML do painel |
| **Controller** | Recebe a entrada, aciona o model, escolhe a view | ...o **fluxo** muda ("depois de emitir, voltar ao totem") | "Recebeu POST no totem → emite senha → redireciona" |

A regra de ouro: **o Model não conhece os outros dois.** Ele não sabe que existe HTML, URL ou botão. Por isso dá para usar o mesmo model numa tela, num teste, num script ou numa API.

### 2.3 MVC na web

Na web, o MVC é sempre um ciclo de **request → response**:

```
Navegador ──request──► Controller ──► Model (consulta/altera o banco)
                           │
                           ▼
                         View (monta o HTML com os dados)
                           │
Navegador ◄──response──────┘
```

É o padrão de Rails, Laravel, Spring MVC, ASP.NET MVC... e do Django, com nomes diferentes.

### 2.4 Como o Django chama as coisas: MTV

O Django organiza o mesmo conceito e chama de **MTV** (*Model–Template–View*):

| MVC clássico | Django | Arquivo | O que faz |
|---|---|---|---|
| Model | **Model** | `models.py` | Igual: dados + regras |
| View (apresentação) | **Template** | `templates/*.html` | Define **como** os dados aparecem |
| Controller | **View** + **URLconf** | `views.py` + `urls.py` | Define **quais** dados aparecem e o que fazer com o request |

**A pegadinha:** a palavra "view" significa coisas diferentes. No Django, a "View" faz o papel do **Controller**, e o "Template" faz o papel da **View** do MVC.

A justificativa da própria documentação do Django: a "view" descreve **quais dados** o usuário vê, não **como** os vê. O "como" é o template. E o "controller", no sentido de quem recebe o request e decide para onde ele vai, é em boa parte **o próprio framework**: os middlewares mais o URLconf despacham o request para a função certa.

Não se prenda ao nome. A divisão de responsabilidades é a mesma.

### 2.5 Comparando com o que você já conhece

| Responsabilidade | Django | Laravel | Express/Nest | Rails |
|---|---|---|---|---|
| Rotas | `urls.py` | `routes/web.php` | `app.get()` / `@Get()` | `routes.rb` |
| Controller | **View** (`views.py`) | Controller | handler / Controller | Controller |
| Tela | **Template** (DTL) | Blade | EJS/Handlebars | ERB |
| Model/ORM | Model + ORM nativo | Eloquent | Prisma/TypeORM | ActiveRecord |
| Migrations | `makemigrations` / `migrate` | `artisan migrate` | Prisma migrate | `rails db:migrate` |
| Validação de entrada | **Form** | FormRequest | Zod / class-validator | validations |
| Middleware | `MIDDLEWARE` | Middleware | `app.use()` | Rack |
| CLI | `manage.py` | `artisan` | — | `rails` |
| CRUD administrativo | **Admin** (pronto) | Nova/Filament | — | ActiveAdmin |

Diferenças culturais importantes:
- **Migrations são geradas, não escritas.** Você edita a classe, e o Django calcula o diff (como o Prisma).
- **O schema vive no model.** Os campos da classe *são* as colunas.
- **"Batteries included":** admin, forms, CSRF, sessões, mensagens e testes já vêm prontos.

### 2.6 Projeto × App

| Conceito | No repositório | O que é |
|---|---|---|
| **Projeto** | `config/` | Configuração do site inteiro (settings, URLs raiz, entrada do servidor). Existe **um** por site. |
| **App** | `queues/` | Um módulo com **uma responsabilidade de negócio**, com seus models, views, URLs e templates. Um projeto pode ter vários. |

Pense no app como um *bounded context* pequeno. Um futuro módulo de relatórios viraria um app `reports` que **lê** os models de `queues`, e `queues` não saberia que `reports` existe.

### 2.7 O caminho de um request no Django

```
Navegador
   │  POST /kiosk/   (kind=P)
   ▼
Middlewares (settings.MIDDLEWARE)     segurança, sessão, CSRF, mensagens   ┐
   ▼                                                                     │ "Controller"
config/urls.py    → include('queues.urls')                               │ (framework
   ▼                                                                     │  + URLconf
queues/urls.py    → 'kiosk/' → views.kiosk                               │  + view)
   ▼                                                                     │
views.kiosk(request)                                                     ┘
   ├─ TicketForm valida a entrada              Form
   ├─ Ticket.objects.create_next('P')          MODEL  → INSERT no banco
   └─ redirect(...)                            302
   ▼
GET /kiosk/ticket/42/ → views.ticket_detail
   └─ render('ticket_detail.html', {...})      TEMPLATE → HTML
   ▼
Navegador exibe "Sua senha é P004"
```

Isso é **SSR**: o servidor monta o HTML completo, e o navegador só exibe.

### 2.8 A regra que guia o projeto inteiro: "fat models, thin views"

| Camada | Pode | Não deve |
|---|---|---|
| **Model** | Regras de negócio, consultas, transações | Saber de `request`, HTTP, HTML |
| **Form** | Validar e converter a entrada | Conter regra de negócio |
| **View** | Ler o request, chamar o model, escolher a resposta | Ter `if`s de negócio, montar SQL |
| **Template** | Exibir, `if`/`for` de apresentação | Fazer consultas ou decidir regra |
| **URL** | Mapear endereço → view | Qualquer lógica |

```python
# ❌ View gorda: a regra fica presa na view
def counter_call(request, counter_id):
    counter = Counter.objects.get(pk=counter_id)
    if counter.is_open:
        Ticket.objects.filter(counter=counter, status='called').update(status='served')
        t = (Ticket.objects.filter(status='waiting', kind='P').first()
             or Ticket.objects.filter(status='waiting', kind='N').first())
        ...

# ✅ View magra: a view coordena, e o model sabe a regra
@require_POST
def counter_call(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.call_next()
    return redirect('queues:counter_detail', counter_id=counter.id)
```

**Por quê?** "Chamar a próxima" é uma regra do negócio. Ela tem que funcionar igual se for disparada por uma tela, por um teste, pelo shell ou por uma API futura. Se estiver dentro da view, só a view sabe executá-la.

---

## 3. O roteiro: em que ordem construir e por quê

### 3.1 Primeiro a infraestrutura, depois uma fatia de cada vez

```
Passo 0-1   infraestrutura: settings + o ciclo URL → View → Template (ainda sem banco)
   │
   ▼
Fatia 1  TOTEM    cria as senhas          (ninguém depende de ninguém)
   │
   ▼
Fatia 2  GUICHÊ   consome as senhas       (precisa de senhas para chamar)
   │
   ▼
Fatia 3  PAINEL   mostra o resultado      (precisa de senhas chamadas)
```

**Por que fatias verticais** (cada fatia passa por todas as camadas: model → regra → teste → URL → view → template) **e não camadas horizontais** (todos os models, depois todas as views, depois todos os templates)?
- **Feedback cedo.** No fim da Fatia 1 você já tem algo funcionando no navegador.
- **Você passa pelo MVC três vezes.** Cada fatia repete o ciclo, e a arquitetura se fixa pela repetição.
- **O model nasce do problema.** O campo `status` só aparece quando o guichê precisa dele. Assim você entende **por que** cada campo existe, em vez de receber um model pronto.

**Por que essa ordem de fatias?** É a ordem da **dependência dos dados**. O guichê não tem o que chamar sem o totem, e o painel não tem o que mostrar sem o guichê. Construir na ordem do fluxo real deixa você testar cada fatia com dados de verdade.

**Dentro de cada fatia, a ordem é sempre de dentro para fora:**

```
1. Model (dados)  →  2. Regra (método)  →  3. Teste  →  4. URL + View  →  5. Template
   "o que existe"    "o que acontece"     "prova"      "como acionar"    "como mostrar"
```

**Por quê?** As camadas de fora dependem das de dentro. A view chama o model, e o template mostra o que a view entrega. Construir de dentro para fora significa que, quando você escreve a view, a regra já existe e já foi testada no shell.

### 3.2 O model vai crescer assim

Cada linha abaixo é uma migration que você vai gerar, na ordem:

| Migration | Passo | O que muda | Por que nesse momento |
|---|---|---|---|
| `0001_initial` | 2 | Cria `Ticket` (tipo, número, data de criação) | O mínimo para existir uma senha |
| `0002_...` | 3 | Nomes em português (`Meta.verbose_name`) | O admin mostrou "Tickets" |
| `0003_ticket_issued_on` | 5 | Data de emissão | A numeração precisa recomeçar por dia |
| `0004_...unique...` | 6 | Constraint única | Dois totens podem gerar o mesmo número |
| `0005_counter_...` | 8 | Cria `Counter` + `status`, `counter`, `called_at` em `Ticket` | O guichê precisa saber quem esperar e quem chamar |
| `0006_...` | 9 | Ordenação e nomes de `Counter` | Listar guichês na home em ordem |
| `0007_...` | 10 | Ordenação FIFO de `Ticket` | A fila precisa de ordem de chegada |

Terminar com 7 migrations pequenas é **normal e saudável**: cada uma conta um pedaço da história do schema, como commits.

---

# Parte II: Construindo

Comandos assumem o venv ativo:

```bash
source venv/bin/activate
```

---

## Passo 0: Preparar o terreno

**Por que primeiro:** antes de qualquer funcionalidade, você precisa de um **ciclo de feedback** que funcione: mudar o código → ver o resultado. Hoje o projeto tem um bug que quebra uma das páginas, e as configurações de idioma e fuso estão no padrão americano. A configuração de fuso **vai importar** no Passo 5.

### 0.1 Settings (`config/settings.py`)

Confira que o app está registrado e ajuste idioma e fuso:

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'queues',
]

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_TZ = True   # já vem True
```

**Por quê:**
- `'queues'` em `INSTALLED_APPS` é o "plug" do app no projeto. Sem isso, o Django não acha seus models (as migrations não são geradas), seus templates nem seu `admin.py`.
- `LANGUAGE_CODE = 'pt-br'`: o admin e as mensagens de validação saem em português.
- `TIME_ZONE`: define o que é "hoje" para o Django. Vamos precisar disso para reiniciar a numeração à meia-noite **de Brasília**.
- `USE_TZ = True`: o banco guarda tudo em UTC, e o Django converte na hora de exibir. É o padrão correto, porque evita confusão com servidores em outros fusos.

### 0.2 Corrigir a rota do guichê

Hoje, abrir `/counter/1/` dá erro:

```
TypeError: counter() got an unexpected keyword argument 'counter_id'
```

A rota `counter/<int:counter_id>/` **captura** o número da URL e o entrega à view como argumento nomeado. A view atual, `def counter(request)`, não declara esse argumento.

**Regra:** todo parâmetro capturado na URL vira argumento da view.

`queues/urls.py`:

```python
from django.urls import path

from . import views

app_name = 'queues'

urlpatterns = [
    path('', views.home, name='home'),
    path('kiosk/', views.kiosk, name='kiosk'),
    path('display/', views.display, name='display'),
    path('counter/<int:counter_id>/', views.counter_detail, name='counter_detail'),
]
```

`queues/views.py`:

```python
from django.shortcuts import render


def home(request):
    return render(request, 'queues/home.html')


def kiosk(request):
    return render(request, 'queues/kiosk.html')


def display(request):
    return render(request, 'queues/display.html')


def counter_detail(request, counter_id):
    return render(request, 'queues/counter.html')
```

**Decisões:**
- **`app_name = 'queues'`** cria um *namespace*: você vai referenciar as rotas como `'queues:kiosk'`, e outro app pode ter sua própria `kiosk` sem conflito.
- **`<int:counter_id>`** é um *converter*. Ele só aceita dígitos (`/counter/abc/` dá 404 sem chegar na view) e entrega um `int`, não uma string.
- **`name=`** permite gerar URLs pelo nome. Se `kiosk/` virar `totem/` um dia, você muda só aqui.
- **Por que renomear `counter` para `counter_detail`?** No Passo 12, dentro dessa view, você vai escrever `counter = get_object_or_404(Counter, ...)`. Com a função também chamada `counter`, o nome da variável e o da função se confundem na leitura. `*_detail` é a convenção do Django para "página de um objeto".

✅ **Checkpoint:** `python manage.py runserver`. As URLs `/`, `/kiosk/`, `/display/` e `/counter/1/` respondem 200 (as três últimas ainda em branco). `/counter/abc/` responde 404.

---

## Passo 1: Primeira página (URL → View → Template)

**Por que agora, e ainda sem banco:** este é o ciclo **Controller → View** do MVC na sua forma mais pura. Entendendo como um request vira HTML sem a complexidade do banco, fica mais fácil depois, quando o Model entrar no meio.

**O problema:** as quatro páginas vão repetir `<html>`, `<head>` e o menu. Copiar e colar o esqueleto em cada arquivo significa que mudar o menu exige editar quatro arquivos.

### 1.1 Template base: `queues/templates/queues/base.html` (arquivo novo)

```django
<!DOCTYPE html>
<html lang="pt-br">
<head>
  <meta charset="UTF-8">
  <title>{% block title %}Sistema de Filas{% endblock %}</title>
</head>
<body>
  <nav>
    <a href="{% url 'queues:home' %}">Início</a> |
    <a href="{% url 'queues:kiosk' %}">Totem</a> |
    <a href="{% url 'queues:display' %}">Painel</a>
  </nav>
  <hr>

  {% block content %}{% endblock %}
</body>
</html>
```

### 1.2 Home: `queues/templates/queues/home.html`

```django
{% extends 'queues/base.html' %}

{% block content %}
  <h1>Sistema de Filas</h1>
  <ul>
    <li><a href="{% url 'queues:kiosk' %}">Totem (retirar senha)</a></li>
    <li><a href="{% url 'queues:display' %}">Painel (chamadas)</a></li>
  </ul>
{% endblock %}
```

O link para o guichê sumiu de propósito. Ele volta no Passo 9, gerado a partir dos guichês **que existem no banco**, em vez de um `/counter/1/` fixo que pode apontar para um guichê inexistente.

### Conceitos

**Herança de templates:** o `base.html` define o esqueleto com **blocos** nomeados, e as páginas filhas fazem `{% extends %}` e preenchem só os blocos que precisam. É o mesmo que `@extends`/`@section` no Blade ou um layout no Rails.

**A linguagem de templates do Django (DTL):**

| Sintaxe | O que faz |
|---|---|
| `{{ variavel }}` | Imprime, com **escape automático de HTML** (proteção contra XSS). |
| `{{ obj.atributo }}` | Acessa atributo, chave de dict ou método sem argumentos. |
| `{{ valor\|filtro:"arg" }}` | Transforma o valor: `default`, `lower`, `yesno`, `date:"H:i"`... |
| `{% tag %}` | Lógica: `if`, `for`, `url`, `extends`, `block`, `csrf_token`. |
| `{% url 'nome' arg %}` | Gera a URL pelo nome da rota. **Nunca escreva links na mão.** |

**Por que a DTL é limitada de propósito?** Você não consegue chamar métodos com argumentos nem escrever expressões complexas. Isso **força** a lógica a ficar na view ou no model. Se um template está difícil de escrever, a lógica provavelmente está na camada errada.

**O que `render()` faz:** carrega o template, preenche com o contexto (um dicionário) e devolve um `HttpResponse`. Toda view do Django recebe um `HttpRequest` e devolve um `HttpResponse`, e `render` é só um atalho.

✅ **Checkpoint:** a home mostra o menu e os dois links. Abra `/kiosk/` e veja que ainda está em branco: esse template ainda não usa o `base.html`, e o Passo 7 resolve isso.

---

# Fatia 1: Totem

O totem **cria** senhas. É a primeira fatia porque não depende de nada: guichê e painel dependem das senhas que ele gera.

---

## Passo 2: O primeiro model (`Ticket`)

**Por que agora:** é a primeira vez que o sistema precisa **guardar** algo. Começamos com o **mínimo** para uma senha existir: tipo e número. `status`, guichê e hora da chamada ainda não fazem sentido, porque ninguém chama senhas ainda. Eles chegam no Passo 8.

`queues/models.py`:

```python
from django.db import models


class Ticket(models.Model):
    """Senha emitida pelo totem."""

    class Kind(models.TextChoices):
        NORMAL = 'N', 'Normal'
        PREFERRED = 'P', 'Preferencial'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    created_at = models.DateTimeField('criada em', auto_now_add=True)

    def __str__(self):
        return self.code

    @property
    def code(self):
        """Código exibido para o cliente: P004, N012..."""
        return f'{self.kind}{self.number:03d}'
```

### Decisões

| Decisão | Por quê |
|---|---|
| Um model é uma classe, e cada atributo `models.XField` é uma coluna | O schema vive no código. Não existe arquivo SQL separado. |
| `models.TextChoices` para `Kind` | É um enum com **valor** gravado no banco (`'P'`) e **rótulo** legível (`'Preferencial'`). De graça, você ganha `ticket.get_kind_display()`, um select no admin e validação nos forms. E escreve `Ticket.Kind.PREFERRED` em vez de `'P'`, sem risco de digitar errado. |
| Valores curtos (`'N'`, `'P'`) | O valor gravado é técnico e estável. O rótulo é o que muda com idioma ou texto. |
| Guardar `kind` + `number`, e não o texto `"P004"` | `P004` é um dado **derivado**, por isso é uma `@property`. Guardar os dados crus permite calcular o maior número (próximo passo) e mudar o formato (`P-4`, `P0004`) sem migration. |
| `PositiveIntegerField` | Número de senha nunca é negativo. O banco garante isso com um `CHECK`. |
| `auto_now_add=True` | O Django preenche sozinho no INSERT, como o `timestamps()` do Laravel. |
| Primeiro argumento (`'tipo'`, `'número'`) | É o `verbose_name` do campo: o nome legível em formulários e no admin, sem mudar o nome da coluna. |
| `__str__` | Como o objeto aparece no shell, no admin e nos logs (`<Ticket: P004>` em vez de `<Ticket: Ticket object (1)>`). |

### Migrations: do model para o banco

```bash
python manage.py makemigrations   # compara models.py com as migrations e gera 0001_initial.py
python manage.py migrate          # aplica no banco
```

**Leia o que foi gerado.** Abra `queues/migrations/0001_initial.py`: é Python descrevendo as operações. Depois veja o SQL real:

```bash
python manage.py sqlmigrate queues 0001
```

```sql
CREATE TABLE "queues_ticket" (
  "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
  "kind" varchar(1) NOT NULL,
  "number" integer unsigned NOT NULL CHECK ("number" >= 0),
  "created_at" datetime NOT NULL);
```

Repare em três coisas:
- O nome da tabela é `<app>_<model>`.
- O `id` foi criado sozinho, porque todo model ganha uma chave primária automática.
- `PositiveIntegerField` virou um `CHECK >= 0`.

**Por que migrations, e não `CREATE TABLE` na mão?** Elas são o **histórico versionado do schema**, e vão para o git junto com o código. Quem clonar o projeto roda `migrate` e tem o mesmo banco que você. Regra de ouro: **nunca altere o banco à mão. Altere o model e gere uma migration.**

### Brincando no shell

```bash
python manage.py shell
```

> O shell do Django já importa seus models automaticamente.

```python
>>> t = Ticket.objects.create(kind='P', number=4)
>>> t
<Ticket: P004>
>>> t.code, t.get_kind_display(), t.created_at
('P004', 'Preferencial', datetime.datetime(2026, 12, 17, 13, 2, ...))
>>> Ticket.objects.all()
<QuerySet [<Ticket: P004>]>
>>> Ticket.objects.filter(kind='N').count()
0
>>> Ticket.objects.create(kind='P', number=4)   # outra P004!
<Ticket: P004>
```

O último comando mostra **o problema que motiva o Passo 4**: quem escolhe o número é quem chama `create()`, e nada impede duplicatas. Apague as senhas de teste com `Ticket.objects.all().delete()`.

✅ **Checkpoint:** `python manage.py showmigrations queues` mostra `[X] 0001_initial`.

---

## Passo 3: Enxergando os dados com o Admin

**Por que agora:** você acabou de criar uma tabela e vai mexer muito nela. Ver os dados numa tela, sem escrever tela nenhuma, acelera tudo daqui em diante. O admin é **ferramenta interna de desenvolvimento e backoffice**, não o produto.

`queues/admin.py`:

```python
from django.contrib import admin

from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['code', 'kind', 'created_at']
    list_filter = ['kind']
    readonly_fields = ['created_at']
```

```bash
python manage.py createsuperuser
```

Entre em `/admin/`. Repare que o menu diz **"Tickets"**, em inglês. Para corrigir, adicione um `Meta` ao `Ticket`, logo abaixo dos campos:

```python
    created_at = models.DateTimeField('criada em', auto_now_add=True)

    class Meta:
        verbose_name = 'senha'
        verbose_name_plural = 'senhas'
```

```bash
python manage.py makemigrations   # gera 0002_alter_ticket_options.py
python manage.py migrate
```

**Curiosidade:** essa migration **não altera o banco**. Rode `python manage.py sqlmigrate queues 0002` e veja `-- (no-op)`: nenhum SQL. O Django registra mudanças de `Meta` no histórico mesmo assim, para que o estado completo do model esteja descrito nas migrations.

### Decisões

| Decisão | Por quê |
|---|---|
| `@admin.register(Ticket)` | Liga o model ao admin. O admin lê os metadados do model (tipos, choices, nomes) e gera listagem, filtros e formulários. |
| `list_display = ['code', ...]` | Aceita campos **e propriedades** (`code`). |
| `readonly_fields = ['created_at']` | Campos `auto_now_add` não são editáveis e por isso nem aparecem no formulário. `readonly_fields` os exibe sem permitir edição. |
| Login só no admin | O sistema em si não tem login. O do admin já vem com `django.contrib.auth`, e você não implementa nada. |

> ⚠️ **O admin não passa pelas regras de negócio.** Ele edita dados "crus". Quando tivermos `create_next()` e `call_next()`, o admin vai continuar permitindo criar uma senha com qualquer número. Ele serve para **inspecionar e corrigir**, não para operar.

✅ **Checkpoint:** crie uma senha pelo admin e veja-a aparecer no shell com `Ticket.objects.all()`. Depois apague.

---

## Passo 4: Primeira regra: numeração sequencial

**O problema (visto no Passo 2):** quem cria a senha escolhe o número. A regra "a próxima senha é a maior + 1" precisa morar num lugar só.

**Onde colocar?** Esta é a primeira decisão de arquitetura do tutorial:
- **Na view?** ❌ Só a view saberia emitir senhas. Testes e shell teriam que duplicar a lógica.
- **Num método da senha** (`ticket.algo()`)? ❌ Para emitir a senha, ela ainda não existe. Não há uma linha sobre a qual agir.
- **No Manager** (`Ticket.objects`)? ✅ O manager representa **a tabela**, e "emitir a próxima" é uma operação sobre a tabela.

> **Regra prática:** age sobre **uma linha** → método do model. Age sobre **a tabela** → manager.

Adicione o manager **acima** da classe `Ticket` e ligue-o a ela:

```python
from django.db import models
from django.db.models import Max


class TicketManager(models.Manager):
    """Operações que valem para a TABELA de senhas, não para uma senha só."""

    def create_next(self, kind):
        """Emite a próxima senha do tipo `kind` (N001, N002...)."""
        last = self.filter(kind=kind).aggregate(last=Max('number'))['last'] or 0
        return self.create(kind=kind, number=last + 1)


class Ticket(models.Model):
    # ... Kind e campos como antes ...

    objects = TicketManager()

    class Meta:
        # ... como antes ...
```

**Por que `objects = TicketManager()`?** Todo model já tem um `objects` padrão (`models.Manager()`). Ao declarar o seu, você **substitui** o padrão por um que sabe tudo o que o padrão sabe (`filter`, `create`...) e mais `create_next`.

**`aggregate(last=Max('number'))`:** vira `SELECT MAX(number) AS last ...` e devolve um dict `{'last': 3}`. Com a tabela vazia, devolve `{'last': None}`, e por isso o `or 0`.

Rode `makemigrations` e veja `No changes detected`: managers são código Python, não schema.

```python
>>> Ticket.objects.create_next('N')
<Ticket: N001>
>>> Ticket.objects.create_next('N')
<Ticket: N002>
>>> Ticket.objects.create_next(Ticket.Kind.PREFERRED)
<Ticket: P001>
```

### Seu primeiro teste

**Por que testar agora, e não no fim?** Você acabou de escrever a primeira **regra de negócio**. Cada regra que entrar daqui em diante vai vir com seu teste, e assim, quando o Passo 5 mudar `create_next`, você vai saber na hora se quebrou o que já funcionava.

`queues/tests.py`:

```python
from django.test import TestCase

from .models import Ticket


class TicketNumberingTests(TestCase):
    def test_each_kind_has_its_own_sequence(self):
        codes = [
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.PREFERRED).code,
        ]
        self.assertEqual(codes, ['N001', 'N002', 'P001'])
```

```bash
python manage.py test queues
# Ran 1 test ... OK
```

**Como os testes do Django funcionam:**
- O `TestCase` cria um **banco de testes separado** (o seu `db.sqlite3` não é tocado).
- Cada teste roda **dentro de uma transação que sofre rollback** no final, então todo teste começa com o banco limpo.
- O teste chama o **model direto**, sem HTTP nem HTML. Isso só é possível porque a regra está no model.

✅ **Checkpoint:** o teste passa. Quebre de propósito (troque `last + 1` por `last + 2`), veja o teste falhar e desfaça.

---

## Passo 5: Segunda regra: recomeçar todo dia

**O problema:** hoje a numeração nunca reinicia. Amanhã de manhã, o primeiro cliente receberia `N347`.

**Primeira ideia:** filtrar pela data de criação, com `filter(kind=kind, created_at__date=hoje)`. Funciona, mas tem dois problemas:
1. **Fuso horário.** `created_at` é gravado em **UTC**. Às 22h em São Paulo já é 01h do dia seguinte em UTC. O Django até converte no lookup `__date`, mas a regra "que dia é esta senha?" passa a depender de uma conversão implícita, em toda consulta.
2. **O próximo passo** vai precisar de uma restrição única por "tipo + número + **dia**". Para isso, o dia precisa ser uma **coluna**.

**Decisão:** criar uma coluna própria para o dia da senha, `issued_on`, calculada **uma vez**, no fuso local, no momento da emissão.

No model, adicione o import e o campo:

```python
from django.utils import timezone
```

```python
    number = models.PositiveIntegerField('número')
    issued_on = models.DateField('emitida em', default=timezone.localdate, editable=False)
    created_at = models.DateTimeField('criada em', auto_now_add=True)
```

E atualize o manager:

```python
    def create_next(self, kind):
        """Emite a próxima senha do tipo `kind` no dia de hoje (N001, N002...)."""
        today = timezone.localdate()
        last = (
            self.filter(kind=kind, issued_on=today)
            .aggregate(last=Max('number'))['last']
        ) or 0
        return self.create(kind=kind, number=last + 1, issued_on=today)
```

```bash
python manage.py makemigrations   # 0003_ticket_issued_on.py
python manage.py migrate
```

### Decisões

| Decisão | Por quê |
|---|---|
| `timezone.localdate()` | Devolve a data de hoje **no `TIME_ZONE` do settings**, e aqui o Passo 0 se paga. Com `TIME_ZONE = 'UTC'`, a numeração reiniciaria às 21h de Brasília. |
| `default=timezone.localdate`, **sem parênteses** | Você passa a **função**, e o Django a chama a cada nova senha. Com parênteses, a data seria calculada **uma vez**, quando o servidor sobe, e todas as senhas ficariam com a data daquele dia. É um bug clássico. |
| O manager passa `issued_on=today` explicitamente | Garante que a data usada no filtro (`MAX`) é **exatamente** a mesma gravada na senha, mesmo se a meia-noite virar entre as duas linhas. |
| `editable=False` | Ninguém deve editar isso em formulários, nem no admin. |
| Senhas antigas | Se já havia senhas no banco, a migration preencheu `issued_on` com a data de hoje. Para dados de estudo, tudo bem. Num sistema real, você escreveria uma *data migration* copiando a data de `created_at`. |

Atualize o admin para ver o campo novo:

```python
    list_filter = ['kind', 'issued_on']
    readonly_fields = ['issued_on', 'created_at']
```

✅ **Checkpoint:** `python manage.py test queues` continua passando. A mudança não quebrou a regra anterior, e é para isso que o teste do Passo 4 existe.

**Exercício:** no shell, compare `timezone.now()` (UTC) com `timezone.localdate()`. Rode depois das 21h e veja as datas diferentes.

---

## Passo 6: Dois totens ao mesmo tempo

**O problema:** `create_next` faz duas coisas, **ler** o maior número e depois **inserir**. Se dois totens clicarem no mesmo instante:

```
Totem A: SELECT MAX → 3
Totem B: SELECT MAX → 3          (A ainda não inseriu)
Totem A: INSERT N004
Totem B: INSERT N004             ❌ duas N004
```

Isso é uma **race condition**. Validação em Python não resolve, porque os dois processos rodam o mesmo Python ao mesmo tempo. Quem precisa garantir é o **banco**.

**Decisão em duas partes:**
1. **O banco proíbe duplicatas** com uma `UniqueConstraint` em (tipo, número, dia).
2. **O código trata a colisão**: se o INSERT falhar, relê o máximo e tenta de novo.

No `Meta` do `Ticket`:

```python
    class Meta:
        verbose_name = 'senha'
        verbose_name_plural = 'senhas'
        constraints = [
            models.UniqueConstraint(
                fields=['kind', 'number', 'issued_on'],
                name='unique_ticket_number_per_day',
            ),
        ]
```

Troque o import e reescreva o manager:

```python
from django.db import IntegrityError, models, transaction
```

```python
    def create_next(self, kind):
        """Emite a próxima senha do tipo `kind` no dia de hoje (N001, N002...)."""
        today = timezone.localdate()
        for attempt in range(3):
            last = (
                self.filter(kind=kind, issued_on=today)
                .aggregate(last=Max('number'))['last']
            ) or 0
            try:
                with transaction.atomic():
                    return self.create(kind=kind, number=last + 1, issued_on=today)
            except IntegrityError:
                # Outro totem emitiu o mesmo número no mesmo instante.
                # Relemos o máximo e tentamos de novo.
                if attempt == 2:
                    raise
```

```bash
python manage.py makemigrations   # 0004_ticket_unique_ticket_number_per_day.py
python manage.py migrate
```

> Se o `migrate` falhar com `UNIQUE constraint failed`, você tem duplicatas criadas no shell durante o Passo 2. Apague com `Ticket.objects.all().delete()` e rode de novo. Isso mostra que **o banco já está te protegendo**.

### Decisões

| Decisão | Por quê |
|---|---|
| Constraint no banco, não `if` no Python | O banco é o único ponto que **todos** os processos compartilham. É a única garantia real contra concorrência. |
| `IntegrityError` | É o erro que o Django levanta quando o banco recusa por violar uma constraint. |
| Até 3 tentativas, depois `raise` | Colisões são raras. Três tentativas resolvem o caso real, e um laço infinito esconderia um bug de verdade. |
| `with transaction.atomic()` **dentro** do `try` | Cria um *savepoint* em volta do INSERT. Sem ele, um `IntegrityError` deixa a transação externa "quebrada", e as próximas consultas falham com `TransactionManagementError`. Isso aparece principalmente nos testes, porque cada `TestCase` já roda dentro de uma transação. |

**Alternativa descartada:** um contador global com `select_for_update` (travar uma linha "contador" a cada emissão). Funciona, mas cria uma tabela extra e serializa todas as emissões. A constraint + retry é mais simples e só "paga" quando há colisão de fato.

✅ **Checkpoint:** testes continuam passando. No shell, tente `Ticket.objects.create(kind='N', number=1, issued_on=timezone.localdate())` duas vezes: a segunda levanta `IntegrityError`.

---

## Passo 7: A tela do totem

**Por que agora:** a regra de emissão está pronta, testada e protegida contra concorrência. Agora falta só **acioná-la** por uma tela. Repare como sobra pouco para a view fazer.

Esta é a primeira vez que o sistema **recebe dados do usuário**, e isso traz três conceitos novos: **Form**, **CSRF** e **PRG**.

### 7.1 Validar a entrada: `queues/forms.py` (arquivo novo)

```python
from django import forms

from .models import Ticket


class TicketForm(forms.Form):
    kind = forms.ChoiceField(choices=Ticket.Kind.choices)
```

**Por que um Form só para um campo?** Porque **toda entrada do navegador é hostil**. Qualquer um abre o DevTools e manda `kind=X`. O Form:
1. **valida**: só aceita os `choices`;
2. **normaliza**: entrega o valor limpo em `form.cleaned_data`;
3. **reporta erros** em `form.errors`, já traduzidos.

**Por que `forms.Form` e não `forms.ModelForm`?** O `ModelForm` gera campos a partir do model e salva com `form.save()`. Aqui, o usuário escolhe **só o tipo**: número e data são calculados por `create_next()`. Com `ModelForm`, o `form.save()` criaria a senha **sem passar pela regra de numeração**.
- Use `ModelForm` quando o formulário é "editar as colunas de uma linha".
- Use `Form` quando a entrada dispara uma **ação de negócio**.

### 7.2 URL nova

Em `queues/urls.py`, adicione a rota da tela "Sua senha é...":

```python
    path('kiosk/', views.kiosk, name='kiosk'),
    path('kiosk/ticket/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),
```

### 7.3 Views

Atualize os imports e substitua `kiosk`. `ticket_detail` é nova:

```python
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import TicketForm
from .models import Ticket


@require_GET
def home(request):
    return render(request, 'queues/home.html')


@require_http_methods(['GET', 'POST'])
def kiosk(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = Ticket.objects.create_next(form.cleaned_data['kind'])
            return redirect('queues:ticket_detail', ticket_id=ticket.id)
    else:
        form = TicketForm()

    return render(request, 'queues/kiosk.html', {
        'form': form,
        'kinds': Ticket.Kind.choices,
    })


@require_GET
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    return render(request, 'queues/ticket_detail.html', {'ticket': ticket})
```

(`display` e `counter_detail` continuam como no Passo 0.)

**A estrutura de `kiosk` é o padrão canônico de formulário no Django.** Vale decorar, porque ela se repete em todo projeto:

```
GET  ─────────────────────────────────► form vazio ──────────► render
POST ──► form com dados ──► válido? ─sim─► executa ação ──► redirect
                                    └não─► form com erros ─► render (mesmo template)
```

Quando o form é inválido, o código cai no `render` final **com o form preenchido e com os erros**.

| Decisão | Por quê |
|---|---|
| `get_object_or_404` | Se a senha não existir, a resposta é **404**, e não um erro 500 (`DoesNotExist` não tratado). |
| `@require_http_methods` / `@require_GET` | Qualquer outro método recebe **405 Method Not Allowed**. O decorator documenta o contrato da view e fecha portas que você não pretendia abrir. Por coerência, `home` também ganha `@require_GET`. |
| A view só chama `create_next` | Toda a regra (numeração, dia, concorrência) ficou no model nos passos anteriores. Este é o "thin view" na prática. |

### 7.4 Templates

Primeiro, um bloco novo no `base.html`, para que páginas possam adicionar tags ao `<head>` (vamos precisar já já):

```django
  <title>{% block title %}Sistema de Filas{% endblock %}</title>
  {% block head %}{% endblock %}
</head>
```

`queues/templates/queues/kiosk.html`:

```django
{% extends 'queues/base.html' %}

{% block title %}Totem{% endblock %}

{% block content %}
  <h1>Retire sua senha</h1>

  {{ form.non_field_errors }}
  {{ form.kind.errors }}

  <form method="post" action="{% url 'queues:kiosk' %}">
    {% csrf_token %}
    {% for value, label in kinds %}
      <button type="submit" name="kind" value="{{ value }}">{{ label }}</button>
    {% endfor %}
  </form>
{% endblock %}
```

`queues/templates/queues/ticket_detail.html` (arquivo novo):

```django
{% extends 'queues/base.html' %}

{% block title %}Senha {{ ticket.code }}{% endblock %}

{% block head %}
  <meta http-equiv="refresh" content="5;url={% url 'queues:kiosk' %}">
{% endblock %}

{% block content %}
  <h1>Sua senha é {{ ticket.code }}</h1>
  <p>Atendimento {{ ticket.get_kind_display|lower }}. Aguarde ser chamado no painel.</p>
  <a href="{% url 'queues:kiosk' %}">Voltar ao totem</a>
{% endblock %}
```

| Decisão | Por quê |
|---|---|
| Dois botões, um form | `<button name="kind" value="P">` só envia `kind=P` quando é ele o clicado. Os botões saem de `Ticket.Kind.choices`, então um tipo novo no model vira um botão novo sem tocar no template. |
| `{% csrf_token %}` | Gera um campo oculto com um token. O `CsrfViewMiddleware` rejeita com **403** qualquer POST sem um token válido. Isso impede que um site malicioso tenha um form apontando para o seu `/kiosk/` e dispare ações com o navegador da vítima. **Todo `<form method="post">` precisa dele.** |
| `<meta http-equiv="refresh" content="5;url=...">` | Volta ao totem em 5 segundos, liberando para o próximo cliente sem nenhuma linha de JS. Usa o bloco `head` que acabamos de criar. |

### 7.5 O padrão PRG (Post/Redirect/Get)

**Por que a view redireciona em vez de renderizar "Sua senha é..." direto?**

```
SEM PRG:                                  COM PRG:
POST /kiosk/ → 200 "Sua senha é P004"     POST /kiosk/ → 302 → GET /kiosk/ticket/42/ → 200
F5 = reenviar o POST → P005 criada ❌     F5 = repetir o GET → mesma P004 ✅
```

Depois de qualquer POST que **altera dados**, responda com `redirect`. O último request no histórico do navegador passa a ser um GET inofensivo. Isso vale para o projeto inteiro.

### 7.6 Testes da tela

Adicione ao `tests.py` (e o import do `reverse`):

```python
from django.urls import reverse
```

```python
class ViewTests(TestCase):
    def test_kiosk_post_creates_ticket_and_redirects(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'P'})

        ticket = Ticket.objects.get()
        self.assertEqual(ticket.code, 'P001')
        self.assertRedirects(response, reverse('queues:ticket_detail', args=[ticket.id]))

    def test_kiosk_rejects_invalid_kind(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'X'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)
```

- **`self.client`** é um navegador falso: faz requests passando por middlewares, URLs, views e templates, sem servidor HTTP. Ele **desliga o CSRF** por padrão, para facilitar.
- **`reverse('queues:kiosk')`** é o `{% url %}` do Python.
- **Duas camadas de teste:** o `TicketNumberingTests` testa a **regra** (model). O `ViewTests` testa o **encanamento HTTP** (redirect, validação). Cada um testa o que é responsabilidade da sua camada.

✅ **Checkpoint (fim da Fatia 1):**
- `python manage.py test queues` → 3 testes OK.
- Clicar gera `N001`, `N002`, `P001`... e a tela volta sozinha ao totem.
- F5 na tela "Sua senha é..." **não** gera senha nova.
- No DevTools, mude o `value` de um botão para `X` e clique: nenhuma senha é criada, e aparece um erro.
- Remova o `{% csrf_token %}` e clique: **403**. Depois coloque de volta.

---

# Fatia 2: Guichê

O guichê **consome** as senhas que o totem cria. Ele precisa de coisas que ainda não existem: saber **quem está esperando**, **quem está sendo atendido** e **por qual guichê**.

---

## Passo 8: O model `Counter` e a ligação com `Ticket`

**Por que agora:** só agora uma senha pode ser chamada, então só agora fazem sentido o guichê, a situação da senha e a hora da chamada. Se esses campos existissem desde o Passo 2, você não saberia para que servem.

### 8.1 O ciclo de vida de uma senha

Antes de escrever código, desenhe os estados:

```
  totem: create_next()      guichê: call_next()        guichê: call_next() de novo
                                                         ou leave()
  ─────────────────► WAITING ─────────────────► CALLED ─────────────────► SERVED
                     (na fila)                  (em atendimento,          (finalizada)
                     counter = null             counter = guichê,
                     called_at = null           called_at = agora)
```

Invariante: **cada guichê tem no máximo 1 senha `CALLED`**. Vamos garantir isso no Passo 11.

### 8.2 Código

Crie `Counter` **acima** do `TicketManager` (e, portanto, acima de `Ticket`):

```python
class Counter(models.Model):
    """Guichê de atendimento."""

    name = models.CharField('nome', max_length=50, unique=True)
    is_open = models.BooleanField('aberto', default=False)

    def __str__(self):
        return self.name
```

No `Ticket`, adicione o enum `Status` e três campos:

```python
    class Kind(models.TextChoices):
        NORMAL = 'N', 'Normal'
        PREFERRED = 'P', 'Preferencial'

    class Status(models.TextChoices):
        WAITING = 'waiting', 'Aguardando'
        CALLED = 'called', 'Em atendimento'
        SERVED = 'served', 'Atendida'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    issued_on = models.DateField('emitida em', default=timezone.localdate, editable=False)
    status = models.CharField(
        'situação', max_length=10, choices=Status.choices, default=Status.WAITING,
    )
    counter = models.ForeignKey(
        Counter,
        verbose_name='guichê',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tickets',
    )
    created_at = models.DateTimeField('criada em', auto_now_add=True)
    called_at = models.DateTimeField('chamada em', null=True, blank=True)
```

```bash
python manage.py makemigrations   # 0005_counter_... (o nome exato pode variar)
python manage.py migrate
python manage.py sqlmigrate queues 0005
```

No SQL, repare que a `ForeignKey` virou a coluna `counter_id ... REFERENCES "queues_counter"`, e que o Django **criou um índice** para ela sozinho.

### Decisões

**Guichê**

| Decisão | Por quê |
|---|---|
| `name` com `unique=True` | Dois "Guichê 1" confundiriam atendentes e o painel. |
| `is_open` com `default=False` | Um guichê recém-cadastrado começa fechado, até alguém entrar. |
| `Counter` declarado antes de `Ticket` | Assim a `ForeignKey(Counter, ...)` usa a classe direto. Se a ordem fosse inversa, você escreveria `ForeignKey('Counter', ...)` (string), que o Django resolve depois. |

**Senha**

| Decisão | Por quê |
|---|---|
| `status` com `TextChoices` | Os três estados do diagrama, com valores em inglês no banco e rótulos em português na tela. |
| `default=Status.WAITING` | Toda senha nasce na fila. As senhas já existentes também viram `waiting` na migration. |
| `status` **e** `called_at` | Dá para inferir um do outro, mas cada um responde uma pergunta diferente e barata: "quem está na fila?" (`status`) e "em que ordem foram chamadas?" (`called_at`, usado no painel). |
| `ForeignKey` em `Ticket` | Um guichê atende várias senhas (1:N), e a FK fica no lado "N". |
| `on_delete=SET_NULL` | Se alguém apagar um guichê no admin, **o histórico de senhas continua existindo**. Com `CASCADE`, apagar o "Guichê 3" apagaria todas as senhas que ele atendeu. |
| `null=True, blank=True` | Senhas na fila não têm guichê. `null` é sobre o **banco** (a coluna aceita NULL), e `blank` é sobre **validação** (um form aceita o campo vazio). Normalmente andam juntos. |
| `related_name='tickets'` | Cria o caminho reverso `counter.tickets.all()`. Sem isso, seria `counter.ticket_set`. |

✅ **Checkpoint:** a migration é aplicada, e os testes continuam passando.

---

## Passo 9: Guichês no Admin e na Home

**Por que agora:** ainda não existe tela para cadastrar guichês, e nem vai existir, porque o cadastro é tarefa de backoffice. O admin resolve isso. E a home, que ficou sem o link do guichê no Passo 1, agora pode listar os guichês **reais**.

### 9.1 Admin completo: `queues/admin.py`

```python
from django.contrib import admin

from .models import Counter, Ticket


@admin.register(Counter)
class CounterAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_open']
    list_editable = ['is_open']


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['code', 'kind', 'status', 'counter', 'created_at', 'called_at']
    list_filter = ['kind', 'status', 'issued_on', 'counter']
    readonly_fields = ['issued_on', 'created_at']
```

- `list_editable` permite abrir e fechar guichês direto na listagem.
- O `status` vira um select, e o `counter` vira um dropdown dos guichês. O admin leu isso dos `choices` e da FK.

Cadastre **"Guichê 1"** e **"Guichê 2"**.

### 9.2 Ordem e nome do guichê

Na home, os guichês devem aparecer em ordem alfabética, e o admin deve dizer "guichês". Adicione ao `Counter`:

```python
    is_open = models.BooleanField('aberto', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'guichê'
        verbose_name_plural = 'guichês'
```

```bash
python manage.py makemigrations   # 0006_alter_counter_options.py
python manage.py migrate
```

**`Meta.ordering`** é a ordem **padrão** de toda consulta ao model. `Counter.objects.all()` passa a sair com `ORDER BY name`, sem você pedir.

### 9.3 Home dinâmica

**Agora a view passa a falar com o Model.** É o primeiro MVC completo do tutorial com os três papéis: a view (controller) pede os dados ao model e os entrega ao template.

```python
from .models import Counter, Ticket


@require_GET
def home(request):
    return render(request, 'queues/home.html', {
        'counters': Counter.objects.all(),
    })
```

O terceiro argumento de `render` é o **contexto**: um dicionário cujas chaves viram variáveis no template.

`queues/templates/queues/home.html`:

```django
{% extends 'queues/base.html' %}

{% block content %}
  <h1>Sistema de Filas</h1>
  <ul>
    <li><a href="{% url 'queues:kiosk' %}">Totem (retirar senha)</a></li>
    <li><a href="{% url 'queues:display' %}">Painel (chamadas)</a></li>
  </ul>

  <h2>Guichês</h2>
  <ul>
    {% for counter in counters %}
      <li>
        <a href="{% url 'queues:counter_detail' counter.id %}">{{ counter.name }}</a>
        ({{ counter.is_open|yesno:"aberto,fechado" }})
      </li>
    {% empty %}
      <li>Nenhum guichê cadastrado. Cadastre em <a href="/admin/">/admin/</a>.</li>
    {% endfor %}
  </ul>
{% endblock %}
```

- `{% for %}...{% empty %}`: o `empty` roda quando a lista está vazia.
- `{% url 'queues:counter_detail' counter.id %}`: o link sai dos dados reais. Apague um guichê no admin, e o link some sozinho.
- `yesno:"aberto,fechado"`: filtro que traduz `True`/`False` para texto.

✅ **Checkpoint:** a home lista os dois guichês, em ordem, com a situação de cada um. Feche um pelo admin (`list_editable`), recarregue a home e veja a mudança.

---

## Passo 10: Consultas com nome de negócio

**Por que agora:** a regra do guichê (próximo passo) e o painel vão perguntar o tempo todo "quem está esperando?" e "quem já foi chamado?". Escrever `filter(status=Ticket.Status.WAITING)` espalhado pelo código esconde a intenção e duplica a regra.

**Queremos escrever:**

```python
Ticket.objects.waiting()
Ticket.objects.waiting().filter(kind='P').count()   # encadeado!
```

Um método no Manager resolveria o primeiro caso, mas não o segundo, porque `filter()` devolve um **QuerySet**, não o Manager. A solução é colocar os filtros num **QuerySet customizado** e gerar o Manager a partir dele.

Substitua a declaração do manager:

```python
class TicketQuerySet(models.QuerySet):
    """Filtros reutilizáveis e encadeáveis: Ticket.objects.waiting().filter(...)"""

    def waiting(self):
        return self.filter(status=Ticket.Status.WAITING)

    def called(self):
        """Toda senha que já foi chamada alguma vez (inclui as já atendidas)."""
        return self.filter(called_at__isnull=False)


class TicketManager(models.Manager.from_queryset(TicketQuerySet)):
    """Operações que valem para a TABELA de senhas, não para uma senha só."""

    def create_next(self, kind):
        # ... igual ao Passo 6 ...
```

**`Manager.from_queryset(TicketQuerySet)`** cria um Manager que expõe os métodos do QuerySet (`Ticket.objects.waiting()`) e ainda aceita métodos próprios que não são filtros (`create_next`). É o equivalente aos *scopes* do Eloquent e do Rails.

### A fila precisa de ordem

Uma fila é **FIFO**: o primeiro a chegar é o primeiro a ser chamado. No `Meta` do `Ticket`:

```python
    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'senha'
        # ...
```

```bash
python manage.py makemigrations   # 0007_alter_ticket_options.py
python manage.py migrate
```

Com isso, `Ticket.objects.waiting().first()` devolve **a mais antiga**. O `id` desempata senhas criadas no mesmo microssegundo.

### QuerySets são preguiçosos (lazy)

```python
>>> qs = Ticket.objects.waiting().filter(kind='P')   # nenhum SQL executado ainda
>>> print(qs.query)                                   # só mostra o SQL montado
SELECT ... FROM "queues_ticket"
WHERE ("queues_ticket"."status" = waiting AND "queues_ticket"."kind" = P)
ORDER BY "queues_ticket"."created_at" ASC, "queues_ticket"."id" ASC
>>> qs.count()                                        # AGORA executa
```

Note o `ORDER BY`, que você não escreveu (vem do `Meta.ordering`), e o `<TicketQuerySet ...>` que aparece no shell: é a sua classe.

O SQL só roda quando você **usa** o resultado: itera num `for`, chama `list()`, `len()`, `.first()`, `.count()` ou `.exists()`, ou imprime no shell. Por isso encadear filtros não custa nada.

### Referência do ORM

| ORM | SQL aproximado |
|---|---|
| `.filter(kind='P')` | `WHERE kind = 'P'` |
| `.exclude(status='served')` | `WHERE NOT status = 'served'` |
| `.filter(called_at__isnull=False)` | `WHERE called_at IS NOT NULL` |
| `.filter(counter__name='Guichê 1')` | `JOIN` automático + `WHERE` |
| `.order_by('-called_at')[:6]` | `ORDER BY called_at DESC LIMIT 6` |
| `.get(pk=1)` | `WHERE id = 1`. Exige **exatamente 1** resultado: levanta `DoesNotExist` ou `MultipleObjectsReturned` |
| `.first()` | `LIMIT 1`, ou `None` se vazio |
| `.count()` / `.exists()` | `COUNT(*)` / `SELECT 1 ... LIMIT 1` |
| `.aggregate(Max('number'))` | `SELECT MAX(number)` |
| `.update(status='served')` | `UPDATE ... SET status = 'served' WHERE ...` |

O `__` (dois underlines) é o operador de *lookup*: `campo__operador` (`called_at__isnull`, `number__gte`) ou `relação__campo` (`counter__name`).

✅ **Checkpoint:** no shell, emita algumas senhas e confira `Ticket.objects.waiting()`, `Ticket.objects.waiting().filter(kind='N').count()` e `Ticket.objects.called()` (que ainda volta vazio).

---

## Passo 11: A regra principal: chamar a próxima senha

**Por que agora:** todas as peças existem: guichê, status, FK, consultas e ordem da fila. Este é o coração do sistema, e vamos construí-lo **do jeito que se faz na vida real**: uma versão ingênua, testes que mostram o que falta e correções uma a uma.

### 11.1 Versão 1: ingênua

Adicione ao `Counter` (abaixo do `__str__`):

```python
    def current_ticket(self):
        """Senha que está sendo atendida agora neste guichê (ou None)."""
        return self.tickets.filter(status=Ticket.Status.CALLED).first()

    def join(self):
        """Atendente entra no guichê: ele volta a poder chamar senhas."""
        self.is_open = True
        self.save(update_fields=['is_open'])

    def call_next(self):
        """Versão 1 (ingênua): chama a mais antiga da fila."""
        ticket = Ticket.objects.waiting().first()
        if ticket is None:
            return None

        ticket.status = Ticket.Status.CALLED
        ticket.counter = self
        ticket.called_at = timezone.now()
        ticket.save(update_fields=['status', 'counter', 'called_at'])
        return ticket
```

**Por que métodos do `Counter`, e não do manager?** Aqui a ação é **deste guichê** ("o Guichê 1 chama a próxima"), ou seja, age sobre uma linha. Compare com `create_next`, que age sobre a tabela.

**`save(update_fields=[...])`:** grava só as colunas listadas. Fica mais rápido e evita sobrescrever um campo que outro processo acabou de mudar.

**`Counter` usa `Ticket`, que é declarado depois?** Sem problema: o corpo do método só roda quando é chamado, e a essa altura o módulo inteiro já foi carregado.

```python
>>> g1 = Counter.objects.get(name='Guichê 1')
>>> Ticket.objects.create_next('N'); Ticket.objects.create_next('P')
>>> g1.call_next()
<Ticket: N001>      # ❌ deveria ser P001
>>> g1.call_next()
<Ticket: P001>
>>> g1.tickets.filter(status='called')
<TicketQuerySet [<Ticket: N001>, <Ticket: P001>]>   # ❌ duas em atendimento
```

### 11.2 Escreva os testes das regras (e veja-os falhar)

Os testes descrevem as **regras de negócio da seção 1**, não a implementação. Adicione ao `tests.py` (e `Counter` ao import):

```python
from .models import Counter, Ticket
```

```python
class CounterRulesTests(TestCase):
    def setUp(self):
        self.counter = Counter.objects.create(name='Guichê 1', is_open=True)

    def test_preferred_is_called_first_even_if_it_arrived_later(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        preferred = Ticket.objects.create_next(Ticket.Kind.PREFERRED)

        self.assertEqual(self.counter.call_next(), preferred)

    def test_calling_next_finishes_the_previous_ticket(self):
        first = Ticket.objects.create_next(Ticket.Kind.NORMAL)
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.counter.call_next()
        self.counter.call_next()

        first.refresh_from_db()
        self.assertEqual(first.status, Ticket.Status.SERVED)

    def test_empty_queue_returns_none(self):
        self.assertIsNone(self.counter.call_next())

    def test_closed_counter_does_not_call(self):
        self.counter.leave()
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.assertIsNone(self.counter.call_next())
        self.assertEqual(Ticket.objects.waiting().count(), 1)

    def test_leave_finishes_current_ticket_and_closes(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        ticket = self.counter.call_next()

        self.counter.leave()

        ticket.refresh_from_db()
        self.counter.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.SERVED)
        self.assertFalse(self.counter.is_open)
```

```bash
python manage.py test queues
```

```
FAIL:  test_preferred_is_called_first_even_if_it_arrived_later
       AssertionError: <Ticket: N001> != <Ticket: P001>
FAIL:  test_calling_next_finishes_the_previous_ticket
       AssertionError: 'called' != Ticket.Status.SERVED
ERROR: test_closed_counter_does_not_call
       AttributeError: 'Counter' object has no attribute 'leave'
ERROR: test_leave_finishes_current_ticket_and_closes
       AttributeError: 'Counter' object has no attribute 'leave'

FAILED (failures=2, errors=2)
```

Esse "vermelho" é o objetivo: agora você tem uma **lista exata** do que falta. Vamos corrigir um de cada vez.

- **`setUp`** roda antes de **cada** teste.
- **`refresh_from_db()`** é necessário porque `first` é um objeto Python em memória, e o banco mudou depois. O objeto não sabe disso até você recarregar.

### 11.3 Correção 1: finalizar a senha anterior

Um guichê atende **uma** pessoa por vez (invariante do Passo 8). Adicione o método auxiliar ao `Counter`:

```python
    def _finish_current(self):
        self.tickets.filter(status=Ticket.Status.CALLED).update(
            status=Ticket.Status.SERVED,
        )
```

E chame-o no início de `call_next`:

```python
    def call_next(self):
        self._finish_current()
        ticket = Ticket.objects.waiting().first()
        # ...
```

**Por que `.update()`?** É um único `UPDATE ... WHERE` no banco, sem carregar objetos no Python. Atenção: `.update()` **não** chama `save()` nem dispara signals. Aqui isso não importa.

**Por que o `_` no nome?** É a convenção Python para "uso interno". Ninguém fora do `Counter` deve finalizar senhas diretamente.

✅ `test_calling_next_finishes_the_previous_ticket` passa.

### 11.4 Correção 2: preferencial primeiro

```python
        waiting = Ticket.objects.waiting()
        ticket = (
            waiting.filter(kind=Ticket.Kind.PREFERRED).first()
            or waiting.filter(kind=Ticket.Kind.NORMAL).first()
        )
```

**Por que duas consultas, e não uma só ordenada?** Daria para fazer `order_by` com uma expressão `Case/When` que põe `'P'` antes de `'N'`. Seria uma consulta só, mas bem menos legível. As duas consultas leem exatamente como a regra: "a preferencial mais antiga; se não houver, a normal mais antiga". E cada uma é um `LIMIT 1` barato. Aqui a clareza vale mais.

✅ `test_preferred_is_called_first_even_if_it_arrived_later` passa.

### 11.5 Correção 3: guichê fechado não chama, e "sair do guichê"

No início de `call_next`:

```python
        if not self.is_open:
            return None
```

E o método `leave`:

```python
    def leave(self):
        """Atendente sai: finaliza quem estava sendo atendido e fecha o guichê."""
        self._finish_current()
        self.is_open = False
        self.save(update_fields=['is_open'])
```

**Por que checar `is_open` no model, se a tela vai esconder o botão?** Esconder o botão é **interface**, não **regra**. Quem mandar o POST na mão (DevTools, `curl`, um script) passaria direto. A regra "guichê fechado não chama" precisa estar onde **todos** os caminhos passam: no model.

✅ Os 5 testes de `CounterRulesTests` passam.

### 11.6 Correção 4: concorrência

Nenhum teste falha, mas existe um bug que testes simples não pegam:

```
Guichê 1: SELECT waiting P → P001
Guichê 2: SELECT waiting P → P001          (G1 ainda não salvou)
Guichê 1: UPDATE P001 → called, G1
Guichê 2: UPDATE P001 → called, G2         ❌ a mesma pessoa chamada em dois lugares
```

E outro: `call_next` faz **duas escritas** (finalizar a atual e chamar a próxima). Se a segunda falhar, a primeira já aconteceu, e o guichê fica sem ninguém, com a senha anterior finalizada.

```python
    @transaction.atomic
    def call_next(self):
        # ...
        waiting = Ticket.objects.waiting().select_for_update()
        # ...

    @transaction.atomic
    def leave(self):
        # ...
```

| Decisão | Por quê |
|---|---|
| `@transaction.atomic` | Todas as escritas do método viram um bloco só: ou tudo acontece, ou nada (rollback). |
| `select_for_update()` | Trava as linhas lidas até o fim da transação. O segundo guichê **espera** o primeiro terminar e então já não vê a P001 como `waiting`. |
| No SQLite | O `select_for_update` é **ignorado**, porque o SQLite já trava o banco inteiro durante a escrita. No PostgreSQL, ele é o que garante a correção. Fica no código para quando você trocar de banco. |

Testar concorrência de verdade exige threads e um banco que suporte travas de linha. Fica como exercício avançado (seção "Ideias para depois").

### 11.7 O `Counter` final

```python
class Counter(models.Model):
    """Guichê de atendimento."""

    name = models.CharField('nome', max_length=50, unique=True)
    is_open = models.BooleanField('aberto', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'guichê'
        verbose_name_plural = 'guichês'

    def __str__(self):
        return self.name

    # ---------- consultas ----------
    def current_ticket(self):
        """Senha que está sendo atendida agora neste guichê (ou None)."""
        return self.tickets.filter(status=Ticket.Status.CALLED).first()

    # ---------- ações (regras de negócio) ----------
    def join(self):
        """Atendente entra no guichê: ele volta a poder chamar senhas."""
        self.is_open = True
        self.save(update_fields=['is_open'])

    @transaction.atomic
    def leave(self):
        """Atendente sai: finaliza quem estava sendo atendido e fecha o guichê."""
        self._finish_current()
        self.is_open = False
        self.save(update_fields=['is_open'])

    @transaction.atomic
    def call_next(self):
        """Finaliza a senha atual e chama a próxima (preferencial primeiro).

        Retorna a senha chamada, ou None se o guichê estiver fechado
        ou se não houver ninguém na fila.
        """
        if not self.is_open:
            return None

        self._finish_current()

        waiting = Ticket.objects.waiting().select_for_update()
        ticket = (
            waiting.filter(kind=Ticket.Kind.PREFERRED).first()
            or waiting.filter(kind=Ticket.Kind.NORMAL).first()
        )
        if ticket is None:
            return None

        ticket.status = Ticket.Status.CALLED
        ticket.counter = self
        ticket.called_at = timezone.now()
        ticket.save(update_fields=['status', 'counter', 'called_at'])
        return ticket

    def _finish_current(self):
        self.tickets.filter(status=Ticket.Status.CALLED).update(
            status=Ticket.Status.SERVED,
        )
```

### 11.8 O guichê inteiro, sem nenhuma tela

```python
>>> g1 = Counter.objects.get(name='Guichê 1')
>>> g1.leave()                       # garante que começamos com o guichê fechado
>>> print(g1.call_next())            # fechado
None
>>> g1.join()
>>> Ticket.objects.create_next('N'); Ticket.objects.create_next('P')
>>> g1.call_next()
<Ticket: P001>
>>> g1.call_next()                   # finaliza P001, chama N001
<Ticket: N001>
>>> g1.current_ticket()
<Ticket: N001>
>>> g1.leave()
>>> g1.current_ticket() is None, g1.is_open
(True, False)
```

Você operou um guichê completo **sem HTML, sem URL, sem view**. Essa é a prova de que a regra está no Model, e de que o resto é só uma forma de acioná-la.

✅ **Checkpoint:** `python manage.py test queues` → 8 testes OK.

---

## Passo 12: A tela do guichê

**Por que agora:** com a regra pronta e testada, a tela do guichê é só "encanamento": botões que chamam `join`, `call_next` e `leave`.

### 12.1 URLs: uma por ação

Em `queues/urls.py`, adicione abaixo de `counter_detail`:

```python
    path('counter/<int:counter_id>/', views.counter_detail, name='counter_detail'),
    path('counter/<int:counter_id>/call/', views.counter_call, name='counter_call'),
    path('counter/<int:counter_id>/join/', views.counter_join, name='counter_join'),
    path('counter/<int:counter_id>/leave/', views.counter_leave, name='counter_leave'),
```

| Decisão | Por quê |
|---|---|
| **Ações são POST, nunca GET** | Navegadores, crawlers e o pré-carregamento de links fazem GET sem perguntar a ninguém. Se `GET /counter/1/call/` chamasse uma senha, um prefetch do navegador poderia chamar alguém. |
| **Uma URL por ação** em vez de `?action=call` | Cada view fica pequena e com um propósito só, e os logs mostram exatamente o que aconteceu. |

### 12.2 Views

Adicione os imports:

```python
from django.contrib import messages
from django.views.decorators.http import require_GET, require_http_methods, require_POST
```

Substitua `counter_detail` e adicione as três views de ação:

```python
@require_GET
def counter_detail(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    return render(request, 'queues/counter.html', {
        'counter': counter,
        'current': counter.current_ticket(),
        'waiting_count': Ticket.objects.waiting().count(),
    })


@require_POST
def counter_call(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    ticket = counter.call_next()
    if ticket is None:
        if counter.is_open:
            messages.info(request, 'Não há senhas na fila.')
        else:
            messages.warning(request, 'Entre no guichê antes de chamar senhas.')
    return redirect('queues:counter_detail', counter_id=counter.id)


@require_POST
def counter_join(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.join()
    return redirect('queues:counter_detail', counter_id=counter.id)


@require_POST
def counter_leave(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.leave()
    messages.info(request, f'{counter.name} fechado.')
    return redirect('queues:counter_detail', counter_id=counter.id)
```

Repare como as três views de ação têm **a mesma forma**: buscar → chamar 1 método do model → redirecionar (PRG). Elas não sabem *como* chamar a próxima senha, só *quem* sabe.

**Por que `counter_detail` calcula `current` e `waiting_count`, em vez de o template chamar `{{ counter.current_ticket }}`?** O template até conseguiria, porque é um método sem argumentos. Mas aí a consulta ao banco ficaria escondida no HTML. Deixando na view, você vê de uma vez **quais consultas a página faz**.

### 12.3 Mensagens "flash"

**O problema:** `counter_call` sabe que "não havia senha", mas responde com um redirect, e o próximo request (o GET) não sabe de nada.

**A solução:** `django.contrib.messages` guarda a mensagem na sessão, e ela é exibida **uma única vez** no próximo request. É o equivalente ao `session()->flash()` do Laravel ou ao `flash[:notice]` do Rails.

Como qualquer página pode ter mensagens, a exibição vai no `base.html`, entre o `<hr>` e o bloco de conteúdo:

```django
  <hr>

  {% if messages %}
    <ul>
      {% for message in messages %}
        <li>{{ message }}</li>
      {% endfor %}
    </ul>
  {% endif %}

  {% block content %}{% endblock %}
```

### 12.4 Template: `queues/templates/queues/counter.html`

```django
{% extends 'queues/base.html' %}

{% block title %}{{ counter.name }}{% endblock %}

{% block content %}
  <h1>{{ counter.name }}</h1>
  <p>Situação: <strong>{{ counter.is_open|yesno:"Aberto,Fechado" }}</strong></p>
  <p>Pessoas aguardando: {{ waiting_count }}</p>

  {% if counter.is_open %}
    <p>Atendendo agora: <strong>{{ current.code|default:"ninguém" }}</strong></p>

    <form method="post" action="{% url 'queues:counter_call' counter.id %}">
      {% csrf_token %}
      <button type="submit">Chamar próxima</button>
    </form>

    <form method="post" action="{% url 'queues:counter_leave' counter.id %}">
      {% csrf_token %}
      <button type="submit">Sair do guichê</button>
    </form>
  {% else %}
    <form method="post" action="{% url 'queues:counter_join' counter.id %}">
      {% csrf_token %}
      <button type="submit">Entrar no guichê</button>
    </form>
  {% endif %}
{% endblock %}
```

- **Botões que alteram estado ficam dentro de `<form method="post">`**, nunca em `<a href>`.
- **`{{ current.code|default:"ninguém" }}`:** se `current` for `None`, a DTL não quebra. `current.code` vira texto vazio, e o `default` assume.
- **O `{% if counter.is_open %}` é só interface.** Quem barra de verdade é o model (Passo 11.5).

### 12.5 Teste

Adicione à classe `ViewTests`:

```python
    def test_counter_actions_only_accept_post(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)

        response = self.client.get(reverse('queues:counter_call', args=[counter.id]))

        self.assertEqual(response.status_code, 405)
```

✅ **Checkpoint (fim da Fatia 2):**
- 9 testes OK.
- Emita `N001` e depois `P001` no totem. No Guichê 1, entre e clique em "Chamar": aparece **P001**.
- "Chamar" de novo: aparece N001, e P001 vira "Atendida" no admin.
- Com a fila vazia: "Não há senhas na fila." Dê F5, e a mensagem some.
- "Sair do guichê": os botões trocam para "Entrar no guichê".
- `/counter/1/call/` pela barra de endereço (GET): **405**.

---

# Fatia 3: Painel

O painel só **lê**: mostra o resultado do que o totem e o guichê fizeram. Por isso é a última fatia e também a mais simples de regra, mas é onde aparece a primeira preocupação de **performance**.

---

## Passo 13: O painel

### 13.1 A consulta

A página precisa da **última chamada** e das **5 anteriores**. Em vez de duas consultas, uma só: as **6 mais recentes**. A primeira é a atual, e o resto é o histórico.

```python
@require_GET
def display(request):
    recent = list(
        Ticket.objects.called()
        .select_related('counter')
        .order_by('-called_at')[:6]
    )
    return render(request, 'queues/display.html', {
        'current': recent[0] if recent else None,
        'history': recent[1:],
    })
```

| Decisão | Por quê |
|---|---|
| `called()`, e não `filter(status=CALLED)` | O painel mostra quem **foi chamado**, inclusive quem já terminou. Por isso usa `called_at IS NOT NULL`. A consulta com nome do Passo 10 se paga aqui. |
| `order_by('-called_at')` | O `-` inverte a ordem: as mais recentes primeiro. Sobrescreve o `Meta.ordering` só nesta consulta. |
| `[:6]` | Vira `LIMIT 6`. Fatiar um QuerySet não busca tudo e corta no Python: o corte vai para o SQL. |
| `list(...)` | Força a execução **uma vez**. Sem isso, `recent[0]` e `recent[1:]` em um QuerySet não avaliado poderiam gerar **duas** consultas. |

### 13.2 O problema N+1 e o `select_related`

O template vai exibir `ticket.counter.name` para cada senha. Sem cuidado:

```
1 consulta para as 6 senhas
+ 1 consulta para o guichê da senha 1
+ 1 consulta para o guichê da senha 2
+ ...
= 7 consultas para uma tela simples  ← "N+1"
```

**`select_related('counter')`** faz o Django buscar o guichê **na mesma consulta**, com um JOIN:

```sql
SELECT queues_ticket.*, queues_counter.*
FROM queues_ticket
LEFT OUTER JOIN queues_counter ON queues_ticket.counter_id = queues_counter.id
WHERE queues_ticket.called_at IS NOT NULL
ORDER BY queues_ticket.called_at DESC
LIMIT 6
```

> **Regra:** `select_related` para FK e OneToOne (o lado "1", resolvido com JOIN). `prefetch_related` para o lado "N" (`counter.tickets`, resolvido com uma segunda consulta + `IN`).

**Veja com os próprios olhos** no shell:

```python
>>> from django.db import connection, reset_queries
>>> from django.conf import settings; settings.DEBUG = True
>>> reset_queries()
>>> for t in Ticket.objects.called()[:6]: t.counter.name
>>> len(connection.queries)      # 1 + N (com 2 senhas chamadas: 3; com 6: 7)
>>> reset_queries()
>>> for t in Ticket.objects.called().select_related('counter')[:6]: t.counter.name
>>> len(connection.queries)      # 1
```

### 13.3 Template: `queues/templates/queues/display.html`

```django
{% extends 'queues/base.html' %}

{% block title %}Painel{% endblock %}

{% block head %}
  <meta http-equiv="refresh" content="3">
{% endblock %}

{% block content %}
  {% if current %}
    <h1>{{ current.code }}</h1>
    <h2>{{ current.counter.name|default:"Guichê removido" }}</h2>
  {% else %}
    <h1>Nenhuma senha chamada ainda</h1>
  {% endif %}

  <h3>Últimas chamadas</h3>
  <ol>
    {% for ticket in history %}
      <li>{{ ticket.code }} → {{ ticket.counter.name|default:"-" }}</li>
    {% empty %}
      <li>-</li>
    {% endfor %}
  </ol>
{% endblock %}
```

| Decisão | Por quê |
|---|---|
| `<meta http-equiv="refresh" content="3">` | É SSR puro: sem JS e sem infraestrutura nova. Para um painel que muda poucas vezes por minuto, 3 segundos de atraso é aceitável. O custo é que cada TV ligada faz 1 request a cada 3s. A evolução (polling JSON, WebSocket) está em "Ideias para depois". |
| `default:"Guichê removido"` | Lembra do `SET_NULL` (Passo 8)? Se o guichê for apagado, `counter` vira `None`, e o painel continua funcionando. |

### 13.4 Teste

Adicione à classe `ViewTests`:

```python
    def test_display_shows_current_and_at_most_five_in_history(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)
        for _ in range(8):
            Ticket.objects.create_next(Ticket.Kind.NORMAL)
        for _ in range(8):
            counter.call_next()

        response = self.client.get(reverse('queues:display'))

        self.assertEqual(response.context['current'].code, 'N008')
        self.assertEqual(len(response.context['history']), 5)
```

**`response.context`** dá acesso ao dicionário que a view passou ao template. Você testa **os dados**, sem precisar fazer parse do HTML.

✅ **Checkpoint (fim da Fatia 3):** abra o painel numa aba e o guichê em outra. Ao chamar, o painel atualiza em até 3s, e depois de 7 chamadas o histórico mostra só 5.

---

## Passo 14: Fechamento

```bash
python manage.py test queues
# Ran 10 tests ... OK
```

### Onde ficou cada coisa (o MVC do projeto)

| Papel no MVC | No Django | No projeto | O que tem lá |
|---|---|---|---|
| **Model** | Model | `models.py` | `Counter`, `Ticket`, `TicketQuerySet`, `TicketManager`: dados, regras, transações |
| **Controller** | URLconf | `urls.py` | 8 rotas: GET para ler, POST para agir |
| **Controller** | View | `views.py` | 8 funções curtas: buscar → acionar o model → render ou redirect |
| **Controller** (auxiliar) | Form | `forms.py` | Validação da entrada do totem |
| **View** | Template | `templates/queues/` | 6 arquivos, herdando de `base.html` |
| — | Admin | `admin.py` | Backoffice gerado a partir dos models |
| — | Migrations | `migrations/` | 7 arquivos: a história do schema |
| — | Testes | `tests.py` | Regras (model) e encanamento HTTP (views) |

### Olhando para trás: por que cada coisa veio quando veio

| Passo | O que entrou | O problema que trouxe essa peça |
|---|---|---|
| 0 | Settings, rota corrigida | Sem ciclo de feedback não dá para avançar |
| 1 | `base.html`, DTL | O esqueleto seria repetido em 4 páginas |
| 2 | Model, migrations | Primeira vez que algo precisa ser **guardado** |
| 3 | Admin, `Meta` | Precisávamos **ver** os dados |
| 4 | Manager, testes | O número da senha era escolhido por quem chamava `create()` |
| 5 | `issued_on`, fuso | A numeração nunca reiniciava |
| 6 | Constraint, retry, savepoint | Dois totens podiam gerar o mesmo número |
| 7 | Form, CSRF, PRG | A primeira entrada vinda do usuário |
| 8 | `Counter`, FK, `status` | Senhas passaram a poder ser chamadas |
| 9 | Contexto na view | A home precisava de dados reais |
| 10 | QuerySet, `ordering` | Filtros repetidos e uma fila sem ordem |
| 11 | Métodos de regra, transações | O coração: chamar a próxima com todas as regras |
| 12 | Views de ação, messages | Acionar as regras e dar feedback depois de um redirect |
| 13 | `select_related` | A primeira tela com risco de N+1 |

---

# Parte III: Referência

## Fluxos completos

### Emitir senha (Totem)

```
Cliente            Navegador              Django                          Banco
  │ clica "Pref."     │                      │                               │
  │──────────────────►│ POST /kiosk/ kind=P  │                               │
  │                   │─────────────────────►│ CsrfViewMiddleware: token ok  │
  │                   │                      │ views.kiosk                   │
  │                   │                      │  TicketForm → válido          │
  │                   │                      │  Ticket.objects.create_next   │
  │                   │                      │──── SELECT MAX(number) ──────►│
  │                   │                      │──── INSERT (P, 4, hoje) ─────►│
  │                   │◄─── 302 /kiosk/ticket/42/                            │
  │                   │ GET /kiosk/ticket/42/│                               │
  │                   │─────────────────────►│ views.ticket_detail           │
  │                   │                      │──── SELECT ... id=42 ────────►│
  │                   │◄── 200 "Sua senha é P004"                            │
  │                   │ (5s) GET /kiosk/     │                               │
```

### Chamar próxima (Guichê)

```
Atendente          Navegador                   Django                          Banco
  │ "Chamar"          │                           │                               │
  │──────────────────►│ POST /counter/1/call/     │                               │
  │                   │──────────────────────────►│ views.counter_call            │
  │                   │                           │  get_object_or_404(Counter,1) │
  │                   │                           │  counter.call_next()          │
  │                   │                           │   BEGIN                       │
  │                   │                           │   UPDATE status=served        │
  │                   │                           │     WHERE counter=1           │
  │                   │                           │       AND status=called ─────►│
  │                   │                           │   SELECT waiting P LIMIT 1 ──►│
  │                   │                           │   (vazio) SELECT waiting N ──►│
  │                   │                           │   UPDATE N002 → called, G1 ──►│
  │                   │                           │   COMMIT                      │
  │                   │◄─ 302 /counter/1/         │                               │
  │                   │ GET /counter/1/           │──── consultas da tela ───────►│
  │                   │◄─ 200 "Atendendo: N002"   │                               │
```

### Painel (a cada 3s)

```
TV                  Django                                         Banco
 │ GET /display/       │                                              │
 │────────────────────►│ views.display                                │
 │                     │── SELECT ... JOIN counter                    │
 │                     │   WHERE called_at NOT NULL                   │
 │                     │   ORDER BY called_at DESC LIMIT 6 ─────────►│
 │◄─ 200 HTML ─────────│ current = [0], history = [1:6]               │
 │ (3s) <meta refresh> │                                              │
```

### Estados do guichê

```
            join()                        call_next()
FECHADO ───────────────► ABERTO ◄────────────────────┐
   ▲                       │  │                      │
   │       leave()         │  └──────────────────────┘
   └───────────────────────┘   (finaliza a atual, chama a próxima)
   (finaliza a atual)

Em FECHADO: call_next() → None (nada muda)
```

---

## Armadilhas comuns

| Sintoma | Causa | Solução |
|---|---|---|
| `TemplateDoesNotExist` | Template fora de `templates/queues/`, ou app fora de `INSTALLED_APPS` | Confira o caminho e o settings |
| `NoReverseMatch` | Nome de rota errado, faltou o namespace (`queues:`) ou o argumento | `{% url 'queues:counter_detail' counter.id %}` |
| `TypeError: ... unexpected keyword argument` | A view não declara o parâmetro capturado da URL | `def view(request, counter_id)` |
| 403 CSRF verification failed | Faltou `{% csrf_token %}` | Adicione dentro do `<form>` |
| F5 cria registro duplicado | A view renderiza depois do POST | PRG: `return redirect(...)` |
| `no such table` | Faltou rodar `migrate` | `makemigrations` + `migrate` |
| Mudei o model e nada mudou | Faltou gerar ou aplicar a migration | `makemigrations` + `migrate` |
| Numeração reinicia às 21h | `TIME_ZONE = 'UTC'` | `'America/Sao_Paulo'` |
| Todas as senhas com a mesma data | `default=timezone.localdate()` com parênteses | Passe a função, sem `()` |
| `UNIQUE constraint failed` no `migrate` | Duplicatas criadas antes da constraint | Apague os dados de teste |
| `TransactionManagementError` | `IntegrityError` capturado sem savepoint | `with transaction.atomic()` dentro do `try` |
| Valor velho depois de `.update()` | O objeto em memória não sabe da mudança | `obj.refresh_from_db()` |
| Página lenta com listas | N+1 ao acessar FK no template | `select_related` / `prefetch_related` |
| `MultipleObjectsReturned` | `.get()` numa consulta que retorna várias linhas | `.filter(...).first()` |

**Por que `templates/queues/` e não só `templates/`?** O Django junta as pastas `templates/` de **todos** os apps num lugar só. Se dois apps tiverem `home.html`, vence o primeiro de `INSTALLED_APPS`. A subpasta com o nome do app funciona como um namespace.

---

## Ideias para depois

Em ordem crescente de dificuldade. Cada uma treina uma camada:

1. **Rechamar** (*view + model*): botão "Chamar de novo" que só atualiza `called_at` da senha atual, para ela voltar ao topo do painel.
2. **Não compareceu** (*model + migration*): novo status `NO_SHOW`. Veja que mudar `choices` gera migration.
3. **Devolver à fila ao sair** (*regra*): `leave()` devolve a senha para `WAITING` em vez de finalizar. Ajuste o teste correspondente primeiro, e veja-o falhar.
4. **Teste da virada do dia** (*testes*): use `unittest.mock.patch` em `timezone.localdate` para simular "amanhã" e provar que a numeração reinicia.
5. **Prioridade justa** (*model + testes*): alternar 2 preferenciais para 1 normal.
6. **Estatísticas** (*ORM*): tempo médio de espera por tipo, com `annotate(wait=F('called_at') - F('created_at'))` e `aggregate(Avg('wait'))`.
7. **Class-Based Views** (*views*): reescreva `display` como `TemplateView` e `ticket_detail` como `DetailView`. Compare com as versões em função.
8. **Painel sem recarregar a página**: uma view com `JsonResponse` e um `fetch` a cada 2s.
9. **Tempo real**: Django Channels + WebSocket, com `call_next()` notificando o painel.
10. **PostgreSQL + teste de concorrência**: troque o banco e escreva um teste com duas threads chamando `call_next()` ao mesmo tempo (`TransactionTestCase`). É aqui que o `select_for_update` passa a valer.

---

## Apêndice: código final

Use para conferir seu código no fim. Os templates finais estão nos passos: `base.html` (1.1 + 7.4 + 12.3), `home.html` (9.3), `kiosk.html` e `ticket_detail.html` (7.4), `counter.html` (12.4), `display.html` (13.3).

### `queues/models.py`

```python
from django.db import IntegrityError, models, transaction
from django.db.models import Max
from django.utils import timezone


class Counter(models.Model):
    """Guichê de atendimento."""

    name = models.CharField('nome', max_length=50, unique=True)
    is_open = models.BooleanField('aberto', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'guichê'
        verbose_name_plural = 'guichês'

    def __str__(self):
        return self.name

    # ---------- consultas ----------
    def current_ticket(self):
        """Senha que está sendo atendida agora neste guichê (ou None)."""
        return self.tickets.filter(status=Ticket.Status.CALLED).first()

    # ---------- ações (regras de negócio) ----------
    def join(self):
        """Atendente entra no guichê: ele volta a poder chamar senhas."""
        self.is_open = True
        self.save(update_fields=['is_open'])

    @transaction.atomic
    def leave(self):
        """Atendente sai: finaliza quem estava sendo atendido e fecha o guichê."""
        self._finish_current()
        self.is_open = False
        self.save(update_fields=['is_open'])

    @transaction.atomic
    def call_next(self):
        """Finaliza a senha atual e chama a próxima (preferencial primeiro).

        Retorna a senha chamada, ou None se o guichê estiver fechado
        ou se não houver ninguém na fila.
        """
        if not self.is_open:
            return None

        self._finish_current()

        waiting = Ticket.objects.waiting().select_for_update()
        ticket = (
            waiting.filter(kind=Ticket.Kind.PREFERRED).first()
            or waiting.filter(kind=Ticket.Kind.NORMAL).first()
        )
        if ticket is None:
            return None

        ticket.status = Ticket.Status.CALLED
        ticket.counter = self
        ticket.called_at = timezone.now()
        ticket.save(update_fields=['status', 'counter', 'called_at'])
        return ticket

    def _finish_current(self):
        self.tickets.filter(status=Ticket.Status.CALLED).update(
            status=Ticket.Status.SERVED,
        )


class TicketQuerySet(models.QuerySet):
    """Filtros reutilizáveis e encadeáveis: Ticket.objects.waiting().filter(...)"""

    def waiting(self):
        return self.filter(status=Ticket.Status.WAITING)

    def called(self):
        """Toda senha que já foi chamada alguma vez (inclui as já atendidas)."""
        return self.filter(called_at__isnull=False)


class TicketManager(models.Manager.from_queryset(TicketQuerySet)):
    """Operações que valem para a TABELA de senhas, não para uma senha só."""

    def create_next(self, kind):
        """Emite a próxima senha do tipo `kind` no dia de hoje (N001, N002...)."""
        today = timezone.localdate()
        for attempt in range(3):
            last = (
                self.filter(kind=kind, issued_on=today)
                .aggregate(last=Max('number'))['last']
            ) or 0
            try:
                with transaction.atomic():
                    return self.create(kind=kind, number=last + 1, issued_on=today)
            except IntegrityError:
                # Outro totem emitiu o mesmo número no mesmo instante.
                # Relemos o máximo e tentamos de novo.
                if attempt == 2:
                    raise


class Ticket(models.Model):
    """Senha emitida pelo totem."""

    class Kind(models.TextChoices):
        NORMAL = 'N', 'Normal'
        PREFERRED = 'P', 'Preferencial'

    class Status(models.TextChoices):
        WAITING = 'waiting', 'Aguardando'
        CALLED = 'called', 'Em atendimento'
        SERVED = 'served', 'Atendida'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    issued_on = models.DateField('emitida em', default=timezone.localdate, editable=False)
    status = models.CharField(
        'situação', max_length=10, choices=Status.choices, default=Status.WAITING,
    )
    counter = models.ForeignKey(
        Counter,
        verbose_name='guichê',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tickets',
    )
    created_at = models.DateTimeField('criada em', auto_now_add=True)
    called_at = models.DateTimeField('chamada em', null=True, blank=True)

    objects = TicketManager()

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'senha'
        verbose_name_plural = 'senhas'
        constraints = [
            models.UniqueConstraint(
                fields=['kind', 'number', 'issued_on'],
                name='unique_ticket_number_per_day',
            ),
        ]

    def __str__(self):
        return self.code

    @property
    def code(self):
        """Código exibido para o cliente: P004, N012..."""
        return f'{self.kind}{self.number:03d}'
```

### `queues/urls.py`

```python
from django.urls import path

from . import views

app_name = 'queues'

urlpatterns = [
    path('', views.home, name='home'),

    path('kiosk/', views.kiosk, name='kiosk'),
    path('kiosk/ticket/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),

    path('display/', views.display, name='display'),

    path('counter/<int:counter_id>/', views.counter_detail, name='counter_detail'),
    path('counter/<int:counter_id>/call/', views.counter_call, name='counter_call'),
    path('counter/<int:counter_id>/join/', views.counter_join, name='counter_join'),
    path('counter/<int:counter_id>/leave/', views.counter_leave, name='counter_leave'),
]
```

### `queues/views.py`

```python
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import TicketForm
from .models import Counter, Ticket


# ---------- Home ----------
@require_GET
def home(request):
    return render(request, 'queues/home.html', {
        'counters': Counter.objects.all(),
    })


# ---------- Totem ----------
@require_http_methods(['GET', 'POST'])
def kiosk(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = Ticket.objects.create_next(form.cleaned_data['kind'])
            return redirect('queues:ticket_detail', ticket_id=ticket.id)
    else:
        form = TicketForm()

    return render(request, 'queues/kiosk.html', {
        'form': form,
        'kinds': Ticket.Kind.choices,
    })


@require_GET
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    return render(request, 'queues/ticket_detail.html', {'ticket': ticket})


# ---------- Painel ----------
@require_GET
def display(request):
    recent = list(
        Ticket.objects.called()
        .select_related('counter')
        .order_by('-called_at')[:6]
    )
    return render(request, 'queues/display.html', {
        'current': recent[0] if recent else None,
        'history': recent[1:],
    })


# ---------- Guichê ----------
@require_GET
def counter_detail(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    return render(request, 'queues/counter.html', {
        'counter': counter,
        'current': counter.current_ticket(),
        'waiting_count': Ticket.objects.waiting().count(),
    })


@require_POST
def counter_call(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    ticket = counter.call_next()
    if ticket is None:
        if counter.is_open:
            messages.info(request, 'Não há senhas na fila.')
        else:
            messages.warning(request, 'Entre no guichê antes de chamar senhas.')
    return redirect('queues:counter_detail', counter_id=counter.id)


@require_POST
def counter_join(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.join()
    return redirect('queues:counter_detail', counter_id=counter.id)


@require_POST
def counter_leave(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.leave()
    messages.info(request, f'{counter.name} fechado.')
    return redirect('queues:counter_detail', counter_id=counter.id)
```

### `queues/tests.py`

```python
from django.test import TestCase
from django.urls import reverse

from .models import Counter, Ticket


class TicketNumberingTests(TestCase):
    def test_each_kind_has_its_own_sequence(self):
        codes = [
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.PREFERRED).code,
        ]
        self.assertEqual(codes, ['N001', 'N002', 'P001'])


class CounterRulesTests(TestCase):
    def setUp(self):
        self.counter = Counter.objects.create(name='Guichê 1', is_open=True)

    def test_preferred_is_called_first_even_if_it_arrived_later(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        preferred = Ticket.objects.create_next(Ticket.Kind.PREFERRED)

        self.assertEqual(self.counter.call_next(), preferred)

    def test_calling_next_finishes_the_previous_ticket(self):
        first = Ticket.objects.create_next(Ticket.Kind.NORMAL)
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.counter.call_next()
        self.counter.call_next()

        first.refresh_from_db()
        self.assertEqual(first.status, Ticket.Status.SERVED)

    def test_empty_queue_returns_none(self):
        self.assertIsNone(self.counter.call_next())

    def test_closed_counter_does_not_call(self):
        self.counter.leave()
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.assertIsNone(self.counter.call_next())
        self.assertEqual(Ticket.objects.waiting().count(), 1)

    def test_leave_finishes_current_ticket_and_closes(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        ticket = self.counter.call_next()

        self.counter.leave()

        ticket.refresh_from_db()
        self.counter.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.SERVED)
        self.assertFalse(self.counter.is_open)


class ViewTests(TestCase):
    def test_kiosk_post_creates_ticket_and_redirects(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'P'})

        ticket = Ticket.objects.get()
        self.assertEqual(ticket.code, 'P001')
        self.assertRedirects(response, reverse('queues:ticket_detail', args=[ticket.id]))

    def test_kiosk_rejects_invalid_kind(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'X'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_counter_actions_only_accept_post(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)

        response = self.client.get(reverse('queues:counter_call', args=[counter.id]))

        self.assertEqual(response.status_code, 405)

    def test_display_shows_current_and_at_most_five_in_history(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)
        for _ in range(8):
            Ticket.objects.create_next(Ticket.Kind.NORMAL)
        for _ in range(8):
            counter.call_next()

        response = self.client.get(reverse('queues:display'))

        self.assertEqual(response.context['current'].code, 'N008')
        self.assertEqual(len(response.context['history']), 5)
```

`forms.py` e `admin.py` finais são os dos passos 7.1 e 9.1.

---

## Comandos, glossário e documentação

### Comandos

```bash
python manage.py runserver               # servidor de desenvolvimento
python manage.py makemigrations          # gera migrations a partir dos models
python manage.py migrate                 # aplica migrations
python manage.py sqlmigrate queues 0001  # mostra o SQL de uma migration
python manage.py showmigrations          # o que foi aplicado
python manage.py shell                   # Python com o projeto carregado
python manage.py createsuperuser         # usuário do /admin
python manage.py test queues             # roda os testes do app
python manage.py check                   # procura erros de configuração
```

### Glossário PT → EN

| Português | No código |
|---|---|
| Totem | `kiosk` |
| Guichê | `counter` |
| Painel | `display` |
| Senha | `ticket` |
| Fila | `queue` |
| Normal / Preferencial | `Kind.NORMAL` / `Kind.PREFERRED` |
| Aguardando / Em atendimento / Atendida | `Status.WAITING` / `Status.CALLED` / `Status.SERVED` |
| Emitir senha | `Ticket.objects.create_next()` |
| Chamar próxima | `call_next()` |
| Entrar / Sair do guichê | `join()` / `leave()` |

### Documentação oficial (para ler junto com cada passo)

- Models: https://docs.djangoproject.com/en/6.1/topics/db/models/
- Consultas (ORM): https://docs.djangoproject.com/en/6.1/topics/db/queries/
- Managers: https://docs.djangoproject.com/en/6.1/topics/db/managers/
- Migrations: https://docs.djangoproject.com/en/6.1/topics/migrations/
- Views e atalhos: https://docs.djangoproject.com/en/6.1/topics/http/shortcuts/
- Templates: https://docs.djangoproject.com/en/6.1/ref/templates/language/
- Forms: https://docs.djangoproject.com/en/6.1/topics/forms/
- Transações: https://docs.djangoproject.com/en/6.1/topics/db/transactions/
- Testes: https://docs.djangoproject.com/en/6.1/topics/testing/overview/
- FAQ sobre MTV × MVC: https://docs.djangoproject.com/en/6.1/faq/general/#django-appears-to-be-a-mvc-framework-but-you-call-the-controller-the-view-and-the-view-the-template-how-come-you-don-t-use-the-standard-names
