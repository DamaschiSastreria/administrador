"""
Sastrería Damaschi - Sistema de alquiler de trajes
Ejecutar:  pip install flask   y luego   python app.py
Abrir en el navegador:  http://127.0.0.1:5000
"""
import sqlite3
from datetime import date, datetime
from flask import Flask, g, render_template, request, redirect, url_for, flash
from jinja2 import DictLoader

app = Flask(__name__)
app.secret_key = "damaschi-2026"
DB = "damaschi.db"


# ---------- Base de datos ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    con = sqlite3.connect(DB)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS alquileres(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL, nombre TEXT NOT NULL, color TEXT NOT NULL,
            fecha_alquiler TEXT NOT NULL, fecha_limite TEXT NOT NULL,
            precio REAL NOT NULL, interes_pct REAL NOT NULL,
            fecha_devolucion TEXT
        );
        CREATE TABLE IF NOT EXISTS config(clave TEXT PRIMARY KEY, valor TEXT);
        INSERT OR IGNORE INTO config VALUES('precio','150000');
        INSERT OR IGNORE INTO config VALUES('interes','10');
    """)
    con.commit()
    con.close()


def get_config():
    r = {x["clave"]: float(x["valor"]) for x in db().execute("SELECT * FROM config")}
    return r["precio"], r["interes"]


# ---------- Cálculo de interés ----------
def calcular(a):
    """Interés = precio x (% / 100) x días de atraso. Se calcula solo."""
    limite = datetime.strptime(a["fecha_limite"], "%Y-%m-%d").date()
    fin = (datetime.strptime(a["fecha_devolucion"], "%Y-%m-%d").date()
           if a["fecha_devolucion"] else date.today())
    dias = max((fin - limite).days, 0)
    interes = a["precio"] * a["interes_pct"] / 100 * dias
    return {**dict(a), "dias": dias, "interes": interes,
            "total": a["precio"] + interes, "devuelto": bool(a["fecha_devolucion"])}


@app.template_filter("gs")
def gs(v):
    return "Gs. " + f"{v:,.0f}".replace(",", ".")


@app.template_filter("fecha")
def fecha(v):
    return datetime.strptime(v, "%Y-%m-%d").strftime("%d/%m/%Y") if v else "—"


# ---------- Rutas ----------
@app.route("/", methods=["GET", "POST"])
def agendar():
    precio_def, interes_def = get_config()
    if request.method == "POST":
        f = request.form
        db().execute(
            "INSERT INTO alquileres(numero,nombre,color,fecha_alquiler,fecha_limite,precio,interes_pct)"
            " VALUES(?,?,?,?,?,?,?)",
            (f["numero"].strip(), f["nombre"].strip(), f["color"].strip(),
             f["fecha_alquiler"], f["fecha_limite"], float(f["precio"]), interes_def))
        db().commit()
        flash(f"Alquiler de {f['nombre'].strip()} agendado correctamente.", "ok")
        return redirect(url_for("clientes"))
    return render_template("agendar.html", precio=precio_def, interes=interes_def,
                           hoy=date.today().isoformat())


@app.route("/clientes")
def clientes():
    filas = [calcular(a) for a in db().execute("SELECT * FROM alquileres ORDER BY id DESC")]
    activos = [a for a in filas if not a["devuelto"]]
    stats = {
        "activos": len(activos),
        "vencidos": sum(1 for a in activos if a["dias"] > 0),
        "pendiente": sum(a["interes"] for a in activos),
    }
    return render_template("clientes.html", filas=filas, stats=stats)


@app.route("/devolver/<int:id>", methods=["POST"])
def devolver(id):
    a = db().execute("SELECT * FROM alquileres WHERE id=?", (id,)).fetchone()
    if a and not a["fecha_devolucion"]:
        db().execute("UPDATE alquileres SET fecha_devolucion=? WHERE id=?",
                     (date.today().isoformat(), id))
        db().commit()
        r = calcular(db().execute("SELECT * FROM alquileres WHERE id=?", (id,)).fetchone())
        if r["interes"] > 0:
            flash(f"{r['nombre']} devolvió el traje con {r['dias']} día(s) de atraso. "
                  f"Debe pagar interés: {gs(r['interes'])} (total a cobrar {gs(r['total'])}).", "debe")
        else:
            flash(f"{r['nombre']} devolvió el traje a tiempo. No debe pagar interés.", "ok")
    return redirect(url_for("clientes"))


@app.route("/eliminar/<int:id>", methods=["POST"])
def eliminar(id):
    db().execute("DELETE FROM alquileres WHERE id=?", (id,))
    db().commit()
    flash("Registro eliminado.", "ok")
    return redirect(url_for("clientes"))


@app.route("/configuracion", methods=["GET", "POST"])
def configuracion():
    if request.method == "POST":
        db().execute("UPDATE config SET valor=? WHERE clave='precio'", (request.form["precio"],))
        db().execute("UPDATE config SET valor=? WHERE clave='interes'", (request.form["interes"],))
        db().commit()
        flash("Tarifas actualizadas. Se aplican a los nuevos alquileres.", "ok")
        return redirect(url_for("configuracion"))
    precio, interes = get_config()
    return render_template("config.html", precio=precio, interes=interes)


# ---------- Plantillas ----------
BASE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sastrería Damaschi</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,wght@0,500;0,700;1,500&family=Figtree:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--ink:#161B2E;--vino:#6E1F3A;--vino2:#52162B;--latón:#B58E4C;--papel:#F4F5F7;--tela:#FFFFFF;
--linea:#DDE0E6;--texto:#1E2233;--suave:#667085;--ok:#2F6B4F;--okbg:#E6F2EB;--malbg:#F8E7EB;
--serif:'Bodoni Moda',Georgia,serif;--sans:'Figtree',system-ui,sans-serif}
*{box-sizing:border-box}
body{margin:0;background:var(--papel);color:var(--texto);font:16px/1.5 var(--sans)}
header{background:var(--ink);
background-image:repeating-linear-gradient(90deg,transparent 0 22px,rgba(255,255,255,.07) 22px 23px);
border-bottom:3px solid var(--latón);color:#fff}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}
.top{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;flex-wrap:wrap;padding-top:30px}
.marca{font-family:var(--serif);font-size:clamp(2rem,5vw,3.1rem);font-weight:700;letter-spacing:.02em;line-height:1}
.marca small{display:block;font:italic 500 1.05rem var(--serif);color:var(--latón);margin-bottom:6px;letter-spacing:.08em}
nav{display:flex;gap:4px}
nav a{color:#C9CEDC;text-decoration:none;padding:12px 20px;border-radius:6px 6px 0 0;font-weight:500}
nav a:hover{color:#fff}
nav a.on{background:var(--papel);color:var(--vino);font-weight:600}
main{padding:34px 0 60px}
h1{font:700 1.9rem var(--serif);margin:0 0 4px;color:var(--ink)}
.sub{color:var(--suave);margin:0 0 26px}
.panel{background:var(--tela);border:1px solid var(--linea);border-radius:8px;padding:28px}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:18px 22px}
label{display:block;font-weight:600;font-size:.92rem;margin-bottom:6px}
input{width:100%;padding:11px 13px;border:1px solid #C6CAD4;border-radius:6px;font:inherit;background:#fff;color:var(--texto)}
input:focus,button:focus-visible,a:focus-visible{outline:3px solid rgba(181,142,76,.55);outline-offset:1px;border-color:var(--latón)}
.hint{font-size:.85rem;color:var(--suave);margin-top:5px}
.btn{background:var(--vino);color:#fff;border:0;padding:12px 24px;border-radius:6px;font:600 1rem var(--sans);cursor:pointer}
.btn:hover{background:var(--vino2)}
.btn.sec{background:transparent;color:var(--vino);border:1px solid var(--vino);padding:7px 14px;font-size:.9rem}
.btn.sec:hover{background:var(--vino);color:#fff}
.link{background:none;border:0;color:var(--suave);cursor:pointer;font:inherit;font-size:.85rem;text-decoration:underline;padding:4px}
.calc{margin-top:22px;padding:16px 18px;background:var(--papel);border-left:4px solid var(--latón);border-radius:4px;font-size:.95rem}
.full{grid-column:1/-1}
.aviso{padding:16px 20px;border-radius:6px;margin-bottom:22px;font-weight:500;border-left:5px solid}
.aviso.ok{background:var(--okbg);border-color:var(--ok);color:#1E4A36}
.aviso.debe{background:var(--malbg);border-color:var(--vino);color:var(--vino2);font-size:1.08rem}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:22px}
.stat{background:var(--tela);border:1px solid var(--linea);border-radius:8px;padding:16px 20px}
.stat b{display:block;font:700 1.8rem var(--serif);color:var(--ink)}
.stat span{color:var(--suave);font-size:.9rem}
.stat.alerta b{color:var(--vino)}
.buscar{margin-bottom:16px}
.tabla{overflow-x:auto;background:var(--tela);border:1px solid var(--linea);border-radius:8px}
table{width:100%;border-collapse:collapse;min-width:860px}
th{text-align:left;font-size:.85rem;color:var(--suave);font-weight:600;padding:13px 16px;border-bottom:2px solid var(--ink);white-space:nowrap}
td{padding:14px 16px;border-bottom:1px solid var(--linea);vertical-align:middle}
tr:last-child td{border-bottom:0}
.n{font-weight:600}.m{color:var(--suave);font-size:.88rem}
.chip{display:inline-block;padding:4px 11px;border-radius:99px;font-size:.84rem;font-weight:600;white-space:nowrap}
.chip.act{background:#E8ECF6;color:#2B3A67}.chip.ven{background:var(--malbg);color:var(--vino)}
.chip.dev{background:var(--okbg);color:var(--ok)}
.der{text-align:right;white-space:nowrap}
.vacio{padding:40px;text-align:center;color:var(--suave)}
@media(max-width:700px){.grid,.stats{grid-template-columns:1fr}nav a{padding:10px 12px}}
</style></head><body>
<header><div class="wrap">
 <div class="top">
  <div class="marca"><small>Sastrería</small>Damaschi</div>
  <nav>
   <a href="{{ url_for('agendar') }}" class="{{ 'on' if request.endpoint=='agendar' }}">Nuevo alquiler</a>
   <a href="{{ url_for('clientes') }}" class="{{ 'on' if request.endpoint=='clientes' }}">Clientes</a>
   <a href="{{ url_for('configuracion') }}" class="{{ 'on' if request.endpoint=='configuracion' }}">Tarifas</a>
  </nav>
 </div>
</div></header>
<main><div class="wrap">
{% with m = get_flashed_messages(with_categories=true) %}{% for c, t in m %}
<div class="aviso {{ c }}" role="status">{{ t }}</div>{% endfor %}{% endwith %}
{% block c %}{% endblock %}
</div></main></body></html>"""

AGENDAR = """{% extends 'base.html' %}{% block c %}
<h1>Nuevo alquiler</h1>
<p class="sub">Registra los datos del cliente y el traje. El interés por atraso se calcula automáticamente.</p>
<form method="post" class="panel">
 <div class="grid">
  <div><label for="nombre">Nombre del cliente</label><input id="nombre" name="nombre" required autocomplete="off"></div>
  <div><label for="numero">Número de contacto</label><input id="numero" name="numero" required inputmode="tel"></div>
  <div><label for="color">Color del traje</label>
   <input id="color" name="color" list="colores" required>
   <datalist id="colores"><option>Negro</option><option>Azul marino</option><option>Gris</option><option>Gris oscuro</option><option>Burdeos</option><option>Verde botella</option><option>Beige</option><option>Blanco</option></datalist></div>
  <div><label for="precio">Precio del alquiler (Gs.)</label><input id="precio" name="precio" type="number" min="0" step="1" value="{{ '%d' % precio }}" required>
   <div class="hint">Tarifa base: puedes cambiarla para este cliente.</div></div>
  <div><label for="fa">Fecha de alquiler</label><input id="fa" name="fecha_alquiler" type="date" value="{{ hoy }}" required></div>
  <div><label for="fl">Plazo de devolución</label><input id="fl" name="fecha_limite" type="date" min="{{ hoy }}" required></div>
 </div>
 <div class="calc">Por cada día de atraso se cobra <b>{{ '%g' % interes }}%</b> del precio:
  <b id="xdia">Gs. 0</b> por día. Se modifica en <a href="{{ url_for('configuracion') }}">Tarifas</a>.</div>
 <p style="margin:22px 0 0"><button class="btn">Agendar alquiler</button></p>
</form>
<script>
const p=document.getElementById('precio'),o=document.getElementById('xdia'),pct={{ interes }};
function f(){o.textContent='Gs. '+Math.round((+p.value||0)*pct/100).toLocaleString('es-PY')}
p.addEventListener('input',f);f();
</script>{% endblock %}"""

CLIENTES = """{% extends 'base.html' %}{% block c %}
<h1>Clientes</h1>
<p class="sub">Todos los alquileres registrados. Marca la devolución para ver si corresponde cobrar interés.</p>
<div class="stats">
 <div class="stat"><b>{{ stats.activos }}</b><span>Trajes en alquiler</span></div>
 <div class="stat {{ 'alerta' if stats.vencidos }}"><b>{{ stats.vencidos }}</b><span>Con plazo vencido</span></div>
 <div class="stat {{ 'alerta' if stats.pendiente }}"><b>{{ stats.pendiente|gs }}</b><span>Interés acumulado hoy</span></div>
</div>
<div class="buscar"><label for="q" class="m" style="font-weight:500">Buscar cliente</label>
 <input id="q" type="search" placeholder="Nombre, número o color del traje" autocomplete="off"></div>
<div class="tabla"><table>
 <thead><tr><th>Cliente</th><th>Traje</th><th>Alquiler</th><th>Plazo</th><th>Estado</th>
  <th class="der">Precio</th><th class="der">Interés</th><th class="der">Acciones</th></tr></thead>
 <tbody id="cuerpo">
 {% for a in filas %}
 <tr data-s="{{ (a.nombre ~ ' ' ~ a.numero ~ ' ' ~ a.color)|lower }}">
  <td><div class="n">{{ a.nombre }}</div><div class="m">{{ a.numero }}</div></td>
  <td>{{ a.color }}</td>
  <td>{{ a.fecha_alquiler|fecha }}</td>
  <td>{{ a.fecha_limite|fecha }}</td>
  <td>{% if a.devuelto %}
    <span class="chip dev">Devuelto {{ a.fecha_devolucion|fecha }}</span>
    <div class="m">{{ 'Con ' ~ a.dias ~ ' día(s) de atraso' if a.dias else 'A tiempo' }}</div>
   {% elif a.dias %}<span class="chip ven">Vencido · {{ a.dias }} día(s)</span>
   {% else %}<span class="chip act">En alquiler</span>{% endif %}</td>
  <td class="der">{{ a.precio|gs }}</td>
  <td class="der">{% if a.interes %}<b style="color:var(--vino)">{{ a.interes|gs }}</b>
    <div class="m">Total {{ a.total|gs }}</div>{% else %}<span class="m">Sin interés</span>{% endif %}</td>
  <td class="der">
   {% if not a.devuelto %}
   <form method="post" action="{{ url_for('devolver', id=a.id) }}" style="display:inline">
    <button class="btn sec">Marcar devuelto</button></form>{% endif %}
   <form method="post" action="{{ url_for('eliminar', id=a.id) }}" style="display:inline"
    onsubmit="return confirm('¿Eliminar este registro?')"><button class="link">Eliminar</button></form>
  </td></tr>
 {% endfor %}
 </tbody></table>
 {% if not filas %}<div class="vacio">Aún no hay alquileres. <a href="{{ url_for('agendar') }}">Agenda el primero.</a></div>{% endif %}
 <div class="vacio" id="nada" hidden>Ningún cliente coincide con la búsqueda.</div>
</div>
<script>
const q=document.getElementById('q'),rows=[...document.querySelectorAll('#cuerpo tr')],nada=document.getElementById('nada');
q.addEventListener('input',()=>{const t=q.value.trim().toLowerCase();let v=0;
 rows.forEach(r=>{const s=r.dataset.s.includes(t);r.hidden=!s;if(s)v++});
 nada.hidden=!(rows.length&&!v)});
</script>{% endblock %}"""

CONFIG = """{% extends 'base.html' %}{% block c %}
<h1>Tarifas</h1>
<p class="sub">Define el precio base del alquiler y el porcentaje de interés diario por atraso.</p>
<form method="post" class="panel" style="max-width:560px">
 <div class="grid" style="grid-template-columns:1fr">
  <div><label for="precio">Precio del alquiler (Gs.)</label>
   <input id="precio" name="precio" type="number" min="0" step="1" value="{{ '%d' % precio }}" required></div>
  <div><label for="interes">Interés por cada día de atraso (%)</label>
   <input id="interes" name="interes" type="number" min="0" step="0.1" value="{{ '%g' % interes }}" required>
   <div class="hint">Se calcula sobre el precio del alquiler, por día.</div></div>
 </div>
 <div class="calc">Ejemplo: con 3 días de atraso el cliente pagaría
  <b id="ej"></b> de interés.</div>
 <p style="margin:22px 0 0"><button class="btn">Guardar tarifas</button></p>
</form>
<script>
const p=document.getElementById('precio'),i=document.getElementById('interes'),e=document.getElementById('ej');
function f(){e.textContent='Gs. '+Math.round((+p.value||0)*(+i.value||0)/100*3).toLocaleString('es-PY')}
p.addEventListener('input',f);i.addEventListener('input',f);f();
</script>{% endblock %}"""

app.jinja_loader = DictLoader({"base.html": BASE, "agendar.html": AGENDAR,
                               "clientes.html": CLIENTES, "config.html": CONFIG})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)