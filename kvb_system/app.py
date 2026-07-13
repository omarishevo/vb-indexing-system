import os
import json
import uuid
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    jsonify, send_file, session, abort
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)
from werkzeug.utils import secure_filename

from models import db, Admin, Application, Document, Notification
from rules import evaluate_eligibility, category_to_qualification_level, VALID_GRADES
from ml_utils import predict_eligibility, model_available
from reports import applications_to_excel, application_decision_pdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "kvb-dev-secret-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'kvb_system.db')}"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "admin_login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return Admin.query.get(int(user_id))

    with app.app_context():
        db.create_all()
        _seed_default_admin()

    register_routes(app)
    return app


def _seed_default_admin():
    if Admin.query.count() == 0:
        admin = Admin(username="admin", email="admin@kvb.go.ke", role="superadmin")
        admin.set_password("KvbAdmin@2026")
        db.session.add(admin)
        db.session.commit()
        print(">> Default admin created -> username: admin | password: KvbAdmin@2026")
        print(">> IMPORTANT: change this password immediately after first login.")


def _allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _gen_reference_no():
    # NOTE: deliberately slash-free so it can be safely used as a single URL
    # path segment in /status/<reference_no> (e.g. KVB-APP-202607-AB12CD).
    return f"KVB-APP-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"


def register_routes(app):

    # ------------------------------------------------------------------
    # PUBLIC / STUDENT SIDE
    # ------------------------------------------------------------------
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/apply", methods=["GET", "POST"])
    def apply():
        if request.method == "GET":
            return render_template("apply.html", valid_grades=VALID_GRADES)

        form = request.form
        applicant = {
            "Gender": form.get("gender"),
            "Category": form.get("category"),
            "Institution Name": form.get("institution_name"),
            "College of graduation": form.get("college_of_graduation"),
            "English Grade": form.get("english_grade"),
            "Kiswahili Grade": form.get("kiswahili_grade"),
            "Biology Grade": form.get("biology_grade"),
            "Chemistry Grade": form.get("chemistry_grade"),
            "Mathematics Grade": form.get("mathematics_grade"),
            "Physics Grade": form.get("physics_grade"),
            "Agriculture Grade": form.get("agriculture_grade"),
        }
        qualification_level = category_to_qualification_level(applicant["Category"])
        applicant["Qualification Level"] = qualification_level

        rule_result = evaluate_eligibility(applicant)

        ml_input = dict(applicant)
        ml_input["Institution Approved"] = rule_result["institution_approved"]
        try:
            ml_input["KCSE Year"] = int(form.get("kcse_year") or 0)
        except ValueError:
            ml_input["KCSE Year"] = 0

        ml_label, ml_conf = predict_eligibility(ml_input)

        application = Application(
            reference_no=_gen_reference_no(),
            full_name=form.get("full_name", "").strip(),
            id_passport_number=form.get("id_passport_number", "").strip(),
            gender=form.get("gender"),
            phone_no=form.get("phone_no"),
            email=form.get("email"),
            kcse_year=ml_input["KCSE Year"] or None,
            english_grade=form.get("english_grade"),
            kiswahili_grade=form.get("kiswahili_grade"),
            biology_grade=form.get("biology_grade"),
            chemistry_grade=form.get("chemistry_grade"),
            mathematics_grade=form.get("mathematics_grade"),
            physics_grade=form.get("physics_grade"),
            agriculture_grade=form.get("agriculture_grade"),
            category=applicant["Category"],
            qualification_level=qualification_level,
            institution_name=applicant["Institution Name"],
            college_of_graduation=applicant["College of graduation"],
            institution_approved=rule_result["institution_approved"],
            rule_eligible=rule_result["eligible"],
            rule_reasons=json.dumps(rule_result["reasons"]),
            ml_prediction=ml_label,
            ml_confidence=ml_conf,
            needs_manual_review=rule_result["needs_manual_review"],
            status="Pending",
        )
        db.session.add(application)
        db.session.commit()

        # Handle document uploads
        files = request.files.getlist("documents")
        for f in files:
            if f and f.filename and _allowed_file(f.filename):
                safe_name = f"{application.id}_{uuid.uuid4().hex[:8]}_{secure_filename(f.filename)}"
                f.save(os.path.join(app.config["UPLOAD_FOLDER"], safe_name))
                doc = Document(
                    application_id=application.id,
                    filename=safe_name,
                    original_name=f.filename,
                    doc_type=request.form.get("doc_type", "General"),
                )
                db.session.add(doc)

        note = Notification(
            application_id=application.id,
            message=(
                f"Application {application.reference_no} submitted. "
                f"Preliminary rule-based verdict: "
                f"{'Eligible' if rule_result['eligible'] else 'Not Eligible'}."
            ),
        )
        db.session.add(note)
        db.session.commit()

        return redirect(url_for("application_status", reference_no=application.reference_no))

    @app.route("/status/<reference_no>")
    def application_status(reference_no):
        application = Application.query.filter_by(reference_no=reference_no).first_or_404()
        reasons = json.loads(application.rule_reasons) if application.rule_reasons else []
        return render_template("application_status.html", app=application, reasons=reasons)

    @app.route("/status", methods=["GET", "POST"])
    def status_lookup():
        if request.method == "POST":
            ref = request.form.get("reference_no", "").strip()
            return redirect(url_for("application_status", reference_no=ref))
        return render_template("status_lookup.html")

    # ------------------------------------------------------------------
    # ADMIN AUTH
    # ------------------------------------------------------------------
    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            username = request.form.get("username")
            password = request.form.get("password")
            admin = Admin.query.filter_by(username=username).first()
            if admin and admin.check_password(password):
                login_user(admin)
                return redirect(url_for("admin_dashboard"))
            flash("Invalid username or password.", "danger")
        return render_template("login.html")

    @app.route("/admin/logout")
    @login_required
    def admin_logout():
        logout_user()
        return redirect(url_for("admin_login"))

    # ------------------------------------------------------------------
    # ADMIN DASHBOARD
    # ------------------------------------------------------------------
    @app.route("/admin")
    @login_required
    def admin_dashboard():
        total = Application.query.count()
        pending = Application.query.filter_by(status="Pending").count()
        approved = Application.query.filter_by(status="Approved").count()
        rejected = Application.query.filter_by(status="Rejected").count()
        eligible_rule = Application.query.filter_by(rule_eligible=True).count()
        needs_review = Application.query.filter_by(needs_manual_review=True, status="Pending").count()
        recent = Application.query.order_by(Application.submitted_at.desc()).limit(8).all()
        return render_template(
            "admin/dashboard.html",
            total=total, pending=pending, approved=approved, rejected=rejected,
            eligible_rule=eligible_rule, needs_review=needs_review, recent=recent,
            model_available=model_available(),
        )

    @app.route("/admin/applications")
    @login_required
    def admin_applications():
        q = request.args.get("q", "").strip()
        status_filter = request.args.get("status", "")
        level_filter = request.args.get("level", "")
        page = request.args.get("page", 1, type=int)

        query = Application.query
        if q:
            like = f"%{q}%"
            query = query.filter(
                db.or_(
                    Application.full_name.ilike(like),
                    Application.reference_no.ilike(like),
                    Application.id_passport_number.ilike(like),
                    Application.institution_name.ilike(like),
                )
            )
        if status_filter:
            query = query.filter_by(status=status_filter)
        if level_filter:
            query = query.filter_by(qualification_level=level_filter)

        pagination = query.order_by(Application.submitted_at.desc()).paginate(
            page=page, per_page=20, error_out=False
        )
        return render_template(
            "admin/applications.html",
            pagination=pagination, q=q, status_filter=status_filter, level_filter=level_filter,
        )

    @app.route("/admin/applications/<int:app_id>")
    @login_required
    def admin_application_detail(app_id):
        application = Application.query.get_or_404(app_id)
        reasons = json.loads(application.rule_reasons) if application.rule_reasons else []
        return render_template("admin/application_detail.html", app=application, reasons=reasons)

    @app.route("/admin/applications/<int:app_id>/decision", methods=["POST"])
    @login_required
    def admin_application_decision(app_id):
        application = Application.query.get_or_404(app_id)
        decision = request.form.get("decision")
        notes = request.form.get("notes", "")

        if decision not in ("Approved", "Rejected"):
            abort(400)

        application.status = decision
        application.admin_notes = notes
        application.reviewed_by = current_user.id
        application.reviewed_at = datetime.utcnow()
        db.session.add(application)

        note = Notification(
            application_id=application.id,
            message=f"Application {application.reference_no} has been {decision.lower()} by admin.",
        )
        db.session.add(note)
        db.session.commit()
        flash(f"Application {application.reference_no} marked as {decision}.", "success")
        return redirect(url_for("admin_application_detail", app_id=app_id))

    @app.route("/admin/analytics")
    @login_required
    def admin_analytics():
        from sqlalchemy import func
        by_status = dict(
            db.session.query(Application.status, func.count(Application.id)).group_by(Application.status).all()
        )
        by_level = dict(
            db.session.query(Application.qualification_level, func.count(Application.id))
            .group_by(Application.qualification_level).all()
        )
        by_gender = dict(
            db.session.query(Application.gender, func.count(Application.id)).group_by(Application.gender).all()
        )
        by_institution = dict(
            db.session.query(Application.institution_name, func.count(Application.id))
            .group_by(Application.institution_name)
            .order_by(func.count(Application.id).desc())
            .limit(10).all()
        )
        rule_vs_ml_agree = Application.query.filter(
            Application.ml_prediction.isnot(None)
        ).count()
        return render_template(
            "admin/analytics.html",
            by_status=by_status, by_level=by_level, by_gender=by_gender,
            by_institution=by_institution, rule_vs_ml_agree=rule_vs_ml_agree,
        )

    # ------------------------------------------------------------------
    # REPORTS / EXPORTS
    # ------------------------------------------------------------------
    @app.route("/admin/export/excel")
    @login_required
    def export_excel():
        applications = Application.query.order_by(Application.submitted_at.desc()).all()
        buf = applications_to_excel(applications)
        return send_file(
            buf, as_attachment=True,
            download_name=f"kvb_applications_{datetime.utcnow().strftime('%Y%m%d')}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    @app.route("/admin/applications/<int:app_id>/export/pdf")
    @login_required
    def export_application_pdf(app_id):
        application = Application.query.get_or_404(app_id)
        buf = application_decision_pdf(application)
        return send_file(
            buf, as_attachment=True,
            download_name=f"{application.reference_no.replace('/', '_')}.pdf",
            mimetype="application/pdf",
        )

    # ------------------------------------------------------------------
    # JSON API (used for AJAX interactions / potential mobile clients)
    # ------------------------------------------------------------------
    @app.route("/api/applications/<int:app_id>", methods=["GET"])
    @login_required
    def api_application(app_id):
        application = Application.query.get_or_404(app_id)
        return jsonify(application.to_dict())

    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html"), 404


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
