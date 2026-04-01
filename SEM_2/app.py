from flask import Flask, render_template, request, redirect, url_for, session, flash
import pandas as pd
import pickle
import os
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Patient, Prediction

app = Flask(__name__)
app.secret_key = 'super_secret_disease_prediction_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///disease_prediction.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# ------------------ LOAD MODELS ------------------

MODEL_PATH = os.path.join("outputs", "models", "heart_model.pkl")

with open(MODEL_PATH, "rb") as f:
    heart_model = pickle.load(f)


# ------------------ ROUTES ------------------

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/heart")
def heart():
    return render_template("heart.html")

@app.route("/comming_soon")
def kidney():
    return render_template("comming_soon.html", disease="Kidney")

@app.route("/comming_soon_liver")
def liver():
    return render_template("comming_soon.html", disease="Liver")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")


# ------------------ AUTHENTICATION & DASHBOARD ------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        mobile = request.form.get("mobile")
        age = request.form.get("age")
        gender = request.form.get("gender")
        password = request.form.get("password")
        
        # Check if email exists
        user = Patient.query.filter_by(email=email).first()
        if user:
            flash("Email address already exists", "danger")
            return redirect(url_for('register'))
            
        hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
        new_patient = Patient(name=name, email=email, mobile=mobile, age=age, gender=gender, password=hashed_pw)
        
        db.session.add(new_patient)
        db.session.commit()
        
        flash("Registration successful. Please login.", "success")
        return redirect(url_for('login'))
        
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        
        user = Patient.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session['patient_id'] = user.id
            session['patient_name'] = user.name
            flash("Logged in successfully", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid email or password", "danger")
            
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop('patient_id', None)
    session.pop('patient_name', None)
    flash("You have been logged out.", "info")
    return redirect(url_for('login'))


@app.route("/dashboard")
def dashboard():
    if 'patient_id' not in session:
        flash("Please log in to access this page.", "danger")
        return redirect(url_for('login'))
        
    patient_id = session['patient_id']
    patient = Patient.query.get(patient_id)
    predictions = Prediction.query.filter_by(patient_id=patient_id).order_by(Prediction.created_at.desc()).limit(5).all()
    total_predictions = Prediction.query.filter_by(patient_id=patient_id).count()
    
    return render_template("dashboard.html", patient=patient, predictions=predictions, total_predictions=total_predictions)


@app.route("/profile")
def profile():
    if 'patient_id' not in session:
        flash("Please log in to access this page.", "danger")
        return redirect(url_for('login'))
        
    patient_id = session['patient_id']
    patient = Patient.query.get(patient_id)
    predictions = Prediction.query.filter_by(patient_id=patient_id).order_by(Prediction.created_at.desc()).all()
    
    return render_template("profile.html", patient=patient, predictions=predictions)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        if email == "admin@smartcare.com" and password == "admin123":
            session['admin_logged_in'] = True
            flash("Admin logged in successfully", "success")
            return redirect(url_for('admin'))
        else:
            flash("Invalid Admin Credentials", "danger")
            
    if not session.get('admin_logged_in'):
        return render_template("admin_login.html")
        
    patients = Patient.query.all()
    predictions = Prediction.query.order_by(Prediction.created_at.desc()).all()
    return render_template("admin.html", patients=patients, predictions=predictions)

@app.route("/admin_logout")
def admin_logout():
    session.pop('admin_logged_in', None)
    flash("Admin logged out", "info")
    return redirect(url_for('home'))

# ------------------ HEART PREDICTION ------------------

@app.route("/predict", methods=["POST"])
def predict():
    try:
        input_data = {
            "Chest_Pain": float(request.form["Chest_Pain"]),
            "Shortness_of_Breath": float(request.form["Shortness_of_Breath"]),
            "Fatigue": float(request.form["Fatigue"]),
            "Palpitations": float(request.form["Palpitations"]),
            "Dizziness": float(request.form["Dizziness"]),
            "Swelling": float(request.form["Swelling"]),
            "Pain_Arms_Jaw_Back": float(request.form["Pain_Arms_Jaw_Back"]),
            "Cold_Sweats_Nausea": float(request.form["Cold_Sweats_Nausea"]),
            "High_BP": float(request.form["High_BP"]),
            "High_Cholesterol": float(request.form["High_Cholesterol"]),
            "Diabetes": float(request.form["Diabetes"]),
            "Smoking": float(request.form["Smoking"]),
            "Obesity": float(request.form["Obesity"]),
            "Sedentary_Lifestyle": float(request.form["Sedentary_Lifestyle"]),
            "Family_History": float(request.form["Family_History"]),
            "Chronic_Stress": float(request.form["Chronic_Stress"]),
            "Gender": float(request.form["Gender"]),
            "Age": float(request.form["Age"])
        }

        features = pd.DataFrame([input_data])

        prediction = heart_model.predict(features)[0]

        probability = None
        if hasattr(heart_model, "predict_proba"):
            probability = heart_model.predict_proba(features)[0][1] * 100

        if int(prediction) == 1:
            result = "High"
            result_full = "Higher Heart Risk Detected"
            advice = "Consult a doctor immediately and monitor your health closely."
            result_class = "danger"
        else:
            result = "Low"
            result_full = "Lower Heart Risk Detected"
            advice = "Maintain a healthy lifestyle and regular checkups."
            result_class = "success"

        # Save prediction if user is logged in
        if 'patient_id' in session:
            new_prediction = Prediction(
                patient_id=session['patient_id'],
                disease_type="Heart",
                risk_result=result,
                probability=round(probability, 2) if probability else None
            )
            db.session.add(new_prediction)
            db.session.commit()

        return render_template(
            "result.html",
            prediction=result_full,
            advice=advice,
            probability=round(probability, 2) if probability else None,
            result_class=result_class
        )

    except Exception as e:
        return render_template(
            "result.html",
            prediction="Prediction Error",
            advice=str(e),
            probability=None,
            result_class="danger"
        )


# ------------------ RUN ------------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)