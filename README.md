# Sistema de Filas em Django

Um sistema de senhas para atendimento, com três telas:

- **Totem** (`/kiosk/`): a pessoa escolhe **Normal** ou **Preferencial** e recebe uma senha (`N001`, `P001`...). A numeração recomeça todo dia.
- **Guichê** (`/counter/<id>/`): o atendente entra no guichê, chama a próxima senha (preferencial primeiro) e sai quando termina.
- **Painel** (`/display/`): mostra a senha chamada agora, em destaque, e as últimas chamadas, com relógio ao vivo.

Tudo em Django puro, com HTML renderizado no servidor e PostgreSQL como banco.

---

## Como este projeto foi feito (e o papel da IA)

Fiz este projeto para **estudar Django**. A IA serviu só de apoio: ela me guiou e explicou os conceitos, mas o aprendizado veio de escrever o código e entender cada parte. Abaixo explico onde ela ajudou e onde o trabalho foi meu.

### O plano foi da IA, o código fui eu que digitei

Antes de começar, pedi para uma IA montar um plano de estudo em forma de tutorial: o [PLANO.md](PLANO.md). Ele não entrega o projeto pronto. Ele constrói o sistema aos poucos e, em cada passo, explica:

- **o que** fazer;
- **por que** fazer naquele momento;
- **como** implementar, com exemplos de código;
- **quais decisões** foram tomadas e quais alternativas foram descartadas;
- um **checkpoint** para conferir se funcionou.

Com o plano em mãos, **digitei o código do backend eu mesmo**, passo a passo, sem copiar e colar. Models, views, URLs, forms, admin e testes foram escritos à mão. Fiz assim porque digitar, errar e corrigir me obrigou a entender cada parte: o ciclo request → URL → view → template, as migrations, o ORM, o padrão PRG, o `select_related` contra o problema N+1, as transações contra concorrência e a ideia de *fat models, thin views*.

### O layout foi feito inteiro com IA

A parte visual (templates estilizados, CSS, fontes e o JavaScript do painel) **foi criada inteira pela IA**. Usei duas skills juntas:

- **grill-me**: a IA me fez perguntas sobre o que eu queria antes de desenhar qualquer coisa;
- **impeccable**: a IA usou essas respostas para criar e refinar o design.

Meu foco era aprender o backend do Django, então deixei o front-end com a IA.

### Resumo

| Parte | Quem fez |
|---|---|
| Plano de estudo, explicações e exemplos ([PLANO.md](PLANO.md)) | IA |
| Código do backend (models, views, URLs, forms, admin, testes) | Eu, digitando à mão seguindo o plano |
| Layout (CSS, estilo dos templates, fontes, JS do painel) | IA, com as skills grill-me + impeccable |

---

## Como rodar

Requisitos: Python 3.12+ e Docker (para o PostgreSQL).

```bash
# 1. Subir o banco
docker compose up -d

# 2. Criar o ambiente virtual e instalar as dependências
python -m venv venv
source venv/bin/activate
pip install "django>=6.1" psycopg2-binary

# 3. Criar as tabelas e um usuário para o admin
python manage.py migrate
python manage.py createsuperuser

# 4. Rodar o servidor
python manage.py runserver
```

Depois, abra <http://127.0.0.1:8000/>. Cadastre os guichês em <http://127.0.0.1:8000/admin/>.

### Testes

```bash
python manage.py test
```

---

## Estrutura

```
config/            # projeto Django (settings, urls)
queues/            # o app do sistema de filas
  models.py        # Ticket e Counter, com as regras de negócio
  views.py         # views magras que só coordenam
  forms.py         # validação do totem
  urls.py          # rotas do totem, guichê e painel
  tests.py         # testes das regras e das telas
  templates/       # HTML
  static/          # CSS, fontes e JS do painel
PLANO.md           # o tutorial usado como guia de estudo
docker-compose.yml # PostgreSQL local
```
