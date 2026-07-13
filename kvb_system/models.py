from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="admin")  # admin / superadmin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Application(db.Model):
    __tablename__ = "applications"
    id = db.Column(db.Integer, primary_key=True)
    reference_no = db.Column(db.String(40), unique=True, nullable=False)

    # Personal details
    full_name = db.Column(db.String(150), nullable=False)
    id_passport_number = db.Column(db.String(40), nullable=False)
    gender = db.Column(db.String(10))
    phone_no = db.Column(db.String(20))
    email = db.Column(db.String(120))

    # Academic / KVB details
    kcse_year = db.Column(db.Integer)
    english_grade = db.Column(db.String(5))
    kiswahili_grade = db.Column(db.String(5))
    biology_grade = db.Column(db.String(5))
    chemistry_grade = db.Column(db.String(5))
    mathematics_grade = db.Column(db.String(5))
    physics_grade = db.Column(db.String(5))
    agriculture_grade = db.Column(db.String(5))

    category = db.Column(db.String(150))
    qualification_level = db.Column(db.String(50))
    institution_name = db.Column(db.String(150))
    college_of_graduation = db.Column(db.String(150))
    institution_approved = db.Column(db.Boolean, default=False)

    # Prediction / decision
    rule_eligible = db.Column(db.Boolean)
    rule_reasons = db.Column(db.Text)  # JSON-encoded list of strings
    ml_prediction = db.Column(db.String(20))
    ml_confidence = db.Column(db.Float)
    needs_manual_review = db.Column(db.Boolean, default=False)

    status = db.Column(db.String(20), default="Pending")  # Pending / Approved / Rejected
    admin_notes = db.Column(db.Text)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("admins.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime)

    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

    documents = db.relationship("Document", backref="application", cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="application", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "reference_no": self.reference_no,
            "full_name": self.full_name,
            "id_passport_number": self.id_passport_number,
            "gender": self.gender,
            "phone_no": self.phone_no,
            "email": self.email,
            "kcse_year": self.kcse_year,
            "category": self.category,
            "qualification_level": self.qualification_level,
            "institution_name": self.institution_name,
            "institution_approved": self.institution_approved,
            "rule_eligible": self.rule_eligible,
            "ml_prediction": self.ml_prediction,
            "ml_confidence": self.ml_confidence,
            "needs_manual_review": self.needs_manual_review,
            "status": self.status,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
        }


class Document(db.Model):
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    doc_type = db.Column(db.String(50))  # e.g. Certificate, ID copy, Passport photo
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
