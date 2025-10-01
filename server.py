# server.py  (replace your current file with this)
import os
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from datetime import date
import psycopg2
import bcrypt

app = FastAPI()

# session secret from env (don't hardcode in production)
SESSION_SECRET = os.environ.get("SESSION_SECRET", "dev-secret-change-me")
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET)

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

# DATABASE connection: prefer env var (Render provides DATABASE_URL)
DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    # psycopg2 sometimes expects "postgresql://" scheme
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    connection = psycopg2.connect(DATABASE_URL)
else:
    # LOCAL DEVELOPMENT FALLBACK (your previous local settings)
    connection = psycopg2.connect(
        dbname="habbitlogger",
        user="postgres",
        password="1234",
        host="localhost",
        port="5432"
    )

cursor = connection.cursor()

# --- (Your existing DB setup queries) ---
cursor.execute(
    """
        CREATE TABLE IF NOT EXISTS user_details (
        id SERIAL PRIMARY KEY,
        email VARCHAR(255) UNIQUE NOT NULL,
        password TEXT NOT NULL
        )
    """
)

cursor.execute(
    """
        CREATE TABLE IF NOT EXISTS habbit_details_tracker(
        id SERIAL PRIMARY KEY,
        user_id INTEGER REFERENCES user_details(id) ON DELETE CASCADE,
        habbit_name TEXT,
        habbit_detail TEXT,
        mon TEXT,
        tue TEXT,
        wed TEXT,
        thur TEXT,
        fri TEXT,
        sat TEXT,
        sun TEXT,
        current_steak INTEGER, 
        created_at TEXT NOT NULL
        )
    """
)

cursor.execute(
    """
        ALTER TABLE habbit_details_tracker
        ADD COLUMN IF NOT EXISTS last_done_date DATE
    """
)

cursor.execute(
    """
        CREATE TABLE IF NOT EXISTS archeive_habbit_details(
        id SERIAL PRIMARY KEY,
        archeive_habbit_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        habbit_name TEXT NOT NULL,
        completed_steak INTEGER,
        habbit_detail TEXT NOT NULL
        )
    """
)
connection.commit()

# --- Your routes (copied from your file) ---
current_steak = 0

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

@app.post("/register", response_class=HTMLResponse)
def register(request: Request, email: str = Form(...), password: str = Form(...), confirmpassword: str = Form(...)):
    register_errors = []

    if password != confirmpassword:
        register_errors.append("Passwords do not match")

    if len(password) < 8:
        register_errors.append("Password Must have a length of 8 characters")

    if "!" not in password and "@" not in password and "#" not in password and "$" not in password and "%" not in password and "^" not in password and "&" not in password and "*" not in password and "(" not in password and ")" not in password and "-" not in password and "_" not in password and "?" not in password and "." not in password and "," not in password and ":" not in password and ";" not in password:
        register_errors.append("Password Must have atleast one special character")

    cursor.execute("SELECT email FROM user_details")
    list_of_email = cursor.fetchall()

    check_emails = []

    for i in list_of_email:
        check_emails.append(i[0])

    if email in check_emails:
        register_errors.append("This email already exists")

    if register_errors:
        return templates.TemplateResponse("register.html", {"request": request, "register_errors": register_errors })

    passw = password.encode("utf-8")
    hashedpass = bcrypt.hashpw(passw, bcrypt.gensalt()).decode("utf-8")

    cursor.execute("INSERT INTO user_details (email, password) VALUES (%s, %s)",
                   (email, hashedpass))
    connection.commit()

    return RedirectResponse(url="/login", status_code=303)

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login", response_class=HTMLResponse)
def login(request: Request, email: str = Form(...), password: str = Form(...)):
    cursor.execute("SELECT email FROM user_details")
    login_details = cursor.fetchall()
    login_emails = []
    for i in login_details:
        login_emails.append(i[0])
    login_errors = []

    if email not in login_emails:
        login_errors.append("The Email is not correct")

    if email in login_emails:
        cursor.execute("SELECT id, password FROM user_details WHERE email = %s", (email,))
        user_id, password_from_db = cursor.fetchone()

        if not bcrypt.checkpw(password.encode('utf-8'), password_from_db.encode('utf-8')):
            login_errors.append("The Password is not correct")

    if login_errors:
        return templates.TemplateResponse("login.html", {"request": request, "login_errors": login_errors})

    request.session["user_id"] = user_id

    return RedirectResponse("/dashboard", status_code=303)

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=303)
    user_id = request.session["user_id"]
    global current_steak

    cursor.execute("SELECT id, habbit_name,habbit_detail FROM habbit_details_tracker WHERE user_id = %s", (user_id,))
    regular_data = cursor.fetchall()

    cursor.execute("SELECT id, habbit_name,habbit_detail FROM archeive_habbit_details WHERE user_id = %s", (user_id,))
    archeived_data = cursor.fetchall()

    if len(regular_data) < 1:
        regular_data = []
    regular_data = reversed(regular_data)

    if len(archeived_data) < 1:
        archeived_data = []
    archeived_data = reversed(archeived_data)

    return templates.TemplateResponse("dashboard.html", {"request": request, "regular_data": regular_data, "archeived_data": archeived_data})

@app.post("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, habbitname: str = Form(), habbitdescription: str = Form(), monday: str = Form(None), tuesday: str = Form(None), wednesday: str = Form(None), thursday: str = Form(None), friday: str = Form(None), saturday: str = Form(None), sunday: str = Form(None)):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=303)

    today = date.today()
    global current_steak

    checkMon = "monday" if monday == "1" else 0
    checkTue = "tuesday" if tuesday == "1" else 0
    checkWed = "wednesday" if wednesday == "1" else 0
    checkThur = "thursday" if thursday == "1" else 0
    checkFri = "friday" if friday == "1" else 0
    checkSat = "saturday" if saturday == "1" else 0
    checkSun = "sunday" if sunday == "1" else 0

    user_id = request.session["user_id"]
    cursor.execute("INSERT INTO habbit_details_tracker (user_id, habbit_name, habbit_detail, mon, tue, wed, thur, fri, sat, sun, current_steak, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                   (user_id, habbitname, habbitdescription, checkMon, checkTue, checkWed, checkThur, checkFri, checkSat, checkSun, current_steak, str(today)))
    connection.commit()
    cursor.execute("SELECT id, habbit_name,habbit_detail FROM habbit_details_tracker")
    regular_data = cursor.fetchall()
    connection.commit()

    if len(regular_data) < 1:
        regular_data = []

    return RedirectResponse("/dashboard", status_code=303)

@app.get("/addhabbit", response_class=HTMLResponse)
def addhabbit(request: Request):
    return templates.TemplateResponse("addhabbit.html", {"request": request})

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)

@app.post("/details/{id}", response_class=HTMLResponse)
@app.get("/details/{id}", response_class=HTMLResponse)
def details(request: Request, id: int):
    user_id = request.session["user_id"]
    cursor.execute("SELECT id, habbit_name, habbit_detail from habbit_details_tracker WHERE user_id = %s AND id =  %s",
                       (user_id, id))
    data = cursor.fetchone()
    global data_id
    data_id = data[0]

    cursor.execute("SELECT current_steak, mon, tue, wed, thur, fri, sat, sun, last_done_date FROM habbit_details_tracker WHERE id = %s",
                   (data_id,))
    row = cursor.fetchone()
    current_steak = row[0]
    last_done_date = row[8]   # new field

    list_of_days = []
    for i in range(1, 8):
        list_of_days.append(row[i])

    today = date.today()
    todayname = today.strftime("%A").lower()

    return templates.TemplateResponse("habbitdetails.html", {
        "request": request,
        "data": data,
        "current_steak": current_steak,
        "todayname": todayname,
        "list_of_days": list_of_days,
        "last_done_date": last_done_date,
        "today": today
    })

@app.get("/archeive", response_class=HTMLResponse)
def archeive(request: Request):
    global data_id
    cursor.execute("SELECT id, user_id, habbit_name, habbit_detail, current_steak from habbit_details_tracker WHERE id = %s",
                   (data_id,))
    archeive_data = cursor.fetchone()

    cursor.execute("INSERT INTO archeive_habbit_details (archeive_habbit_id, user_id, habbit_name, habbit_detail, completed_steak) VALUES (%s, %s, %s, %s, %s)",
                   (archeive_data[0], archeive_data[1], archeive_data[2], archeive_data[3], archeive_data[4]))

    cursor.execute("DELETE from habbit_details_tracker WHERE id = %s",
                   (data_id,))
    connection.commit()
    return RedirectResponse("/dashboard", status_code=303)

@app.get("/archeivedetails/{id}", response_class=HTMLResponse)
def archeive_details(request: Request, id: int):
    user_id = request.session["user_id"]
    cursor.execute("SELECT id, habbit_name, habbit_detail, completed_steak from archeive_habbit_details WHERE user_id = %s AND id =  %s",
                       (user_id, id))
    data = cursor.fetchone()
    global archeive_data_id
    archeive_data_id = data[0]
    completed_steak = data[3]
    return templates.TemplateResponse("archeivedhabbitdetails.html", {"request": request, "data": data, "completed_steak": completed_steak})

@app.get("/delete", response_class=HTMLResponse)
def delete(request: Request):
    global archeive_data_id
    cursor.execute("DELETE FROM archeive_habbit_details WHERE id = %s",
                   (archeive_data_id,))
    connection.commit()

    return RedirectResponse("/dashboard", status_code=303)

@app.post("/increasesteak", response_class=HTMLResponse)
def increase_steak(request: Request, todayDoneOrNot: str = Form(None)):
    global data_id

    today = date.today()

    # get current steak + last_done_date
    cursor.execute("SELECT current_steak, last_done_date FROM habbit_details_tracker WHERE id = %s", (data_id,))
    row = cursor.fetchone()
    current_steak = row[0]
    last_done_date = row[1]

    # only increase if not already done today
    if todayDoneOrNot == "1" and (last_done_date is None or last_done_date != today):
        current_steak = current_steak + 1
        cursor.execute(
            "UPDATE habbit_details_tracker SET current_steak = %s, last_done_date = %s WHERE id = %s",
            (current_steak, today, data_id)
        )
        connection.commit()

    return RedirectResponse(f"/details/{data_id}", status_code=303)


# Run locally with optional PORT env var
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8007))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
