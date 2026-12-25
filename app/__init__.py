import os, sys
from datetime import date, datetime, timedelta
from functools import wraps
from flask import Flask, redirect, url_for, flash, render_template, g, request
from flask_login import current_user
from markupsafe import Markup
from werkzeug.security import generate_password_hash

# Ensure project root is on sys.path (critical for Render deployment)
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from config import DevConfig, ProdConfig
from .extensions import db, login_manager, cors

_basedir = _project_root
_sidebar_cache = {"data": None, "time": 0}


def scheduled_backup():
    """Scheduled daily backup function"""
    try:
        import shutil
        backup_dir = os.path.join(_basedir, 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        db_path = os.path.join(_basedir, 'instance', 'institute.db')
        
        if os.path.exists(db_path):
            today_str = date.today().isoformat()
            backup_name = f'auto_backup_{today_str}.db'
            backup_path = os.path.join(backup_dir, backup_name)
            
            if not os.path.exists(backup_path):
                shutil.copy2(db_path, backup_path)
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Scheduled backup created: {backup_name}")
                
                # Clean up old backups (keep last 30 days)
                cutoff_date = date.today() - timedelta(days=30)
                for filename in os.listdir(backup_dir):
                    if filename.startswith('auto_backup_') and filename.endswith('.db'):
                        file_path = os.path.join(backup_dir, filename)
                        file_date = datetime.fromtimestamp(os.path.getmtime(file_path)).date()
                        if file_date < cutoff_date:
                            os.remove(file_path)
                            print(f"Removed old backup: {filename}")
    except Exception as e:
        print(f"Scheduled backup error: {e}")


def create_app(config_object=None):
    if config_object is None:
        env = os.environ.get('FLASK_ENV', 'development')
        config_object = DevConfig if env == 'development' else ProdConfig

    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')
    app.config.from_object(config_object)
    db_url = (os.environ.get('DATABASE_URL') or 'sqlite:///institute.db').strip().strip('"').strip("'")
    if db_url.startswith('postgres://'):
        db_url = 'postgresql' + db_url[len('postgres'):]
    # Render/Neon may provide a SQLAlchemy URL using the psycopg 3 driver
    # name. This project installs psycopg2-binary, so use that driver unless
    # psycopg 3 is explicitly installed.
    if db_url.startswith('postgresql+psycopg://'):
        db_url = 'postgresql+psycopg2://' + db_url[len('postgresql+psycopg://'):]
    elif db_url.startswith('postgresql://'):
        # SQLAlchemy 2.1 may select psycopg 3 for the generic PostgreSQL
        # scheme. Pin the driver explicitly because this app installs
        # psycopg2-binary, not psycopg 3.
        db_url = 'postgresql+psycopg2://' + db_url[len('postgresql://'):]
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
    if db_url.startswith('sqlite'):
        engine_opts = {
            'connect_args': {'check_same_thread': False},
            'pool_pre_ping': True,
        }
        if ':memory:' in db_url or os.environ.get('FLASK_ENV') == 'testing':
            from sqlalchemy.pool import StaticPool
            engine_opts['poolclass'] = StaticPool
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = engine_opts
    else:
        # Configure pooling for Postgres. Use environment variables to tune.
        # If using pgbouncer in transaction pooling mode, set USE_PGBOUNCER=true
        use_pgbouncer = os.environ.get('USE_PGBOUNCER', '').lower() in ('1', 'true', 'yes')
        if use_pgbouncer:
            try:
                from sqlalchemy.pool import NullPool
                app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'poolclass': NullPool, 'pool_pre_ping': True}
            except Exception:
                app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
        else:
            pool_size = int(os.environ.get('DB_POOL_SIZE', '10'))
            max_overflow = int(os.environ.get('DB_MAX_OVERFLOW', '20'))
            pool_timeout = int(os.environ.get('DB_POOL_TIMEOUT', '30'))
            app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
                'pool_size': pool_size,
                'max_overflow': max_overflow,
                'pool_timeout': pool_timeout,
                'pool_pre_ping': True,
            }

    db.init_app(app)
    login_manager.init_app(app)
    cors.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'

    from .models import User
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from .services.ai_engine import AIEngine
    from .services.notifier import Notifier
    from .services.messenger import Messenger
    from .services.sms_service import SmsService
    from .services.accounting import AccountingService

    app.ai_engine = AIEngine()
    app.notifier = Notifier(app)
    app.messenger = Messenger(app)
    app.sms_service = SmsService(app)
    app.accounting = AccountingService(app)

    from .routes.auth import auth_bp
    from .routes.dashboard import dashboard_bp
    from .routes.courses import courses_bp
    from .routes.students import students_bp
    from .routes.tutors import tutors_bp
    from .routes.enquiries import enquiries_bp
    from .routes.fees import fees_bp
    from .routes.expenses import expenses_bp
    from .routes.attendance import attendance_bp
    from .routes.leaves import leaves_bp
    from .routes.reports import reports_bp
    from .routes.admin import admin_bp
    from .routes.google_sync import google_sync_bp
    from .routes.api import api_bp
    from .routes.notifications import notifications_bp
    from .routes.whatsapp import whatsapp_bp
    from .routes.sms_routes import sms_bp
    from .routes.accounting import accounting_bp
    from .routes.payroll_routes import payroll_bp
    from .routes.exam_routes import exams_bp
    from .routes.chat import chat_bp
    from .routes.extras import extras_bp
    from .routes.notifications import notifications_bp
    from .routes.tasks import tasks_bp
    from .routes.funding import funding_bp
    from .routes.student_lifecycle import student_lifecycle_bp
    from .routes.accounts import accounts_bp
    from .routes.health import health_bp

    blueprints = [
        auth_bp, dashboard_bp, courses_bp, students_bp, tutors_bp,
        enquiries_bp, fees_bp, expenses_bp, attendance_bp, leaves_bp,
        reports_bp, admin_bp, google_sync_bp, api_bp,
        notifications_bp, whatsapp_bp, sms_bp, accounting_bp,         payroll_bp, exams_bp,
        chat_bp,
        extras_bp,
        tasks_bp,
        funding_bp,
        student_lifecycle_bp,
        accounts_bp,
        health_bp,
    ]
    for bp in blueprints:
        app.register_blueprint(bp)

    @app.context_processor
    def inject_sidebar_counts():
        from time import time
        # Sidebar counts are informational; avoid five COUNT queries on the
        # first navigation after a short-lived cache expires.
        if time() - _sidebar_cache["time"] < 300 and _sidebar_cache["data"]:
            return _sidebar_cache["data"]
        from .models import User, Student, Tutor, Course, Enquiry
        try:
            data = {
                'student_count': Student.query.count(),
                'staff_count': Tutor.query.count(),
                'course_count': Course.query.count(),
                'enquiry_count': Enquiry.query.count(),
                'admin_count': User.query.filter(User.role == 'Admin').count(),
            }
        except Exception:
            data = {'student_count': 0, 'staff_count': 0, 'admin_count': 0, 'course_count': 0, 'enquiry_count': 0}
        _sidebar_cache["data"] = data
        _sidebar_cache["time"] = time()
        return data

    @app.context_processor
    def inject_notifications():
        from .models import Notification
        if not current_user.is_authenticated:
            return {'unread_notification_count': 0, 'recent_notifications': []}
        try:
            unread = Notification.query.filter_by(user_id=current_user.id, read_at=None)
            return {'unread_notification_count': unread.count(),
                    'recent_notifications': unread.order_by(Notification.created_at.desc()).limit(5).all()}
        except Exception:
            # PostgreSQL marks the transaction failed after a missing-table or
            # transient query error; clear it before the page performs other
            # lazy-loaded queries.
            db.session.rollback()
            return {'unread_notification_count': 0, 'recent_notifications': []}

    @app.context_processor
    def inject_globals():
        _empty_svgs = {
            'students': '<svg viewBox="0 0 120 100" fill="none"><circle cx="38" cy="30" r="12" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><path d="M20 68c0-10 8-18 18-18s18 8 18 18" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><circle cx="82" cy="28" r="10" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><path d="M68 62c0-8 6.5-14.5 14-14.5S96 54 96 62" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><circle cx="60" cy="72" r="20" stroke="currentColor" stroke-width="2" fill="none" stroke-dasharray="4 4" opacity="0.5"/></svg>',
            'courses': '<svg viewBox="0 0 120 100" fill="none"><rect x="20" y="14" width="80" height="72" rx="8" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="34" y1="36" x2="86" y2="36" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="34" y1="50" x2="72" y2="50" stroke="currentColor" stroke-width="2" opacity="0.15"/><line x1="34" y1="64" x2="60" y2="64" stroke="currentColor" stroke-width="2" opacity="0.1"/></svg>',
            'enquiries': '<svg viewBox="0 0 120 100" fill="none"><rect x="28" y="10" width="64" height="80" rx="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="40" y1="32" x2="80" y2="32" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="40" y1="44" x2="72" y2="44" stroke="currentColor" stroke-width="2" opacity="0.15"/><line x1="40" y1="56" x2="68" y2="56" stroke="currentColor" stroke-width="2" opacity="0.1"/><path d="M96 66l10 10-10-10z" stroke="currentColor" stroke-width="2" fill="none" opacity="0.6"/></svg>',
            'expenses': '<svg viewBox="0 0 120 100" fill="none"><rect x="30" y="16" width="60" height="68" rx="4" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="42" y1="36" x2="78" y2="36" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="42" y1="48" x2="66" y2="48" stroke="currentColor" stroke-width="2" opacity="0.15"/><line x1="42" y1="60" x2="54" y2="60" stroke="currentColor" stroke-width="2" opacity="0.1"/></svg>',
            'fees': '<svg viewBox="0 0 120 100" fill="none"><circle cx="60" cy="44" r="22" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><path d="M52 38h16v12H52z" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><line x1="60" y1="28" x2="60" y2="22" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="60" y1="66" x2="60" y2="72" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="42" y1="44" x2="36" y2="44" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="78" y1="44" x2="84" y2="44" stroke="currentColor" stroke-width="2" opacity="0.2"/></svg>',
            'exams': '<svg viewBox="0 0 120 100" fill="none"><rect x="34" y="12" width="52" height="76" rx="4" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="44" y1="32" x2="62" y2="32" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="44" y1="44" x2="58" y2="44" stroke="currentColor" stroke-width="2" opacity="0.15"/><line x1="44" y1="56" x2="68" y2="56" stroke="currentColor" stroke-width="2" opacity="0.1"/><path d="M78 66l14 14-14-14zM92 80l-6-6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'attendance': '<svg viewBox="0 0 120 100" fill="none"><rect x="24" y="14" width="72" height="72" rx="8" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="24" y1="34" x2="96" y2="34" stroke="currentColor" stroke-width="2" opacity="0.1"/><line x1="48" y1="14" x2="48" y2="4" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="72" y1="14" x2="72" y2="4" stroke="currentColor" stroke-width="2" opacity="0.2"/><circle cx="60" cy="66" r="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'leaves': '<svg viewBox="0 0 120 100" fill="none"><rect x="24" y="12" width="72" height="76" rx="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="24" y1="34" x2="96" y2="34" stroke="currentColor" stroke-width="2" opacity="0.1"/><line x1="48" y1="12" x2="48" y2="4" stroke="currentColor" stroke-width="2" opacity="0.2"/><line x1="72" y1="12" x2="72" y2="4" stroke="currentColor" stroke-width="2" opacity="0.2"/><circle cx="60" cy="66" r="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'payroll': '<svg viewBox="0 0 120 100" fill="none"><rect x="26" y="18" width="68" height="64" rx="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><rect x="36" y="28" width="48" height="12" rx="3" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><rect x="36" y="48" width="32" height="10" rx="2" stroke="currentColor" stroke-width="2" fill="none" opacity="0.12"/><path d="M86 60l14 14-14-14z" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'backups': '<svg viewBox="0 0 120 100" fill="none"><ellipse cx="60" cy="72" rx="32" ry="10" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><rect x="36" y="24" width="48" height="48" rx="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><rect x="44" y="34" width="32" height="6" rx="2" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><rect x="44" y="46" width="24" height="6" rx="2" stroke="currentColor" stroke-width="2" fill="none" opacity="0.12"/><path d="M74 16l10 10-10-10z" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'sync': '<svg viewBox="0 0 120 100" fill="none"><path d="M36 60c0-13 11-24 24-24s24 11 24 24" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><circle cx="84" cy="60" r="12" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><path d="M84 52v8h8" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity="0.2"/><circle cx="36" cy="60" r="12" stroke="currentColor" stroke-width="2" fill="none" opacity="0.2"/><path d="M36 52v8h-8" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity="0.2"/></svg>',
            'salary': '<svg viewBox="0 0 120 100" fill="none"><rect x="26" y="20" width="68" height="60" rx="6" stroke="currentColor" stroke-width="2" fill="none" opacity="0.3"/><line x1="40" y1="38" x2="80" y2="38" stroke="currentColor" stroke-width="2" opacity="0.15"/><circle cx="60" cy="58" r="4" stroke="currentColor" stroke-width="2" fill="none" opacity="0.5"/></svg>',
            'general': '<svg viewBox="0 0 120 100" fill="none"><circle cx="60" cy="42" r="24" stroke="currentColor" stroke-width="2" fill="none" opacity="0.25"/><line x1="78" y1="60" x2="92" y2="74" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity="0.25"/></svg>',
        }
        def empty_state(title, subtitle=None, type='general', cta_url=None, cta_text=None, cta_icon=None, colspan=None, cta_attrs=''):
            svg = _empty_svgs.get(type, _empty_svgs['general'])
            icon = cta_icon or 'bi-' + {'students':'people-fill','courses':'journal-code','enquiries':'question-circle-fill','expenses':'receipt','fees':'wallet2','exams':'pencil-square','attendance':'calendar2-check','leaves':'calendar-range','payroll':'cash-stack','backups':'hdd-stack-fill','sync':'arrow-repeat','salary':'calculator-fill','general':'inbox-fill'}.get(type, 'inbox-fill')
            cta = ''
            if cta_url and cta_text:
                cta = f'<a href="{cta_url}" class="empty-state-cta" {cta_attrs}><i class="bi {icon} me-1"></i> {cta_text}</a>'
            html = f'''<div class="empty-state"><div class="empty-state-illustration">{svg}</div><div class="empty-state-content"><h4 class="empty-state-title">{title}</h4>'''
            if subtitle:
                html += f'<p class="empty-state-subtitle">{subtitle}</p>'
            html += f'{cta}</div></div>'
            if colspan:
                html = f'<td colspan="{colspan}" class="empty-state-td">{html}</td>'
            return Markup(html)
        return dict(empty_state=empty_state)

    @app.context_processor
    def inject_payment_methods():
        from .services.payment_methods import (
            PAYMENT_METHODS, METHOD_LABELS, DEFAULT_PAYMENT_METHOD,
            METHOD_GROUPS, METHOD_COLORS, METHOD_TYPE, method_icon,
        )
        return {
            'payment_methods': list(PAYMENT_METHODS),
            'method_labels': dict(METHOD_LABELS),
            'default_payment_method': DEFAULT_PAYMENT_METHOD,
            'method_groups': list(METHOD_GROUPS),
            'method_colors': dict(METHOD_COLORS),
            'method_type': dict(METHOD_TYPE),
            'method_icon': method_icon,
            'method_icon_map': {m: method_icon(m) for m in list(PAYMENT_METHODS) + ['Others']},
        }

    if app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
        from sqlalchemy import event
        with app.app_context():
            @event.listens_for(db.get_engine(), 'connect')
            def set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute('PRAGMA journal_mode=WAL')
                cursor.execute('PRAGMA synchronous=NORMAL')
                cursor.execute('PRAGMA cache_size=-8000')
                cursor.execute('PRAGMA busy_timeout=5000')
                cursor.execute('PRAGMA temp_store=MEMORY')
                cursor.close()
    with app.app_context():
        # Notifications were added after the original production schema.
        # Create only this additive table on every startup so deployments do
        # not depend on the broader optional migration switch.
        try:
            from .models import Notification
            Notification.__table__.create(bind=db.engine, checkfirst=True)
        except Exception as e:
            db.session.rollback()
            print(f"Notification table setup skipped: {e}", flush=True)
        # Password reset tokens are also an additive feature. Ensure the
        # table exists on deployments where AUTO_MIGRATE is disabled; the
        # forgot-password page otherwise fails on its first token query.
        try:
            from .models import PasswordResetToken
            PasswordResetToken.__table__.create(bind=db.engine, checkfirst=True)
        except Exception as e:
            db.session.rollback()
            print(f"Password reset token table setup skipped: {e}", flush=True)
        # Payroll settings/records were introduced after some production
        # databases were created.  Ensure these additive tables exist even
        # when the broader AUTO_MIGRATE switch is disabled, so the payroll
        # page can read and save tutor settings on legacy deployments.
        try:
            from .models import TutorPayrollSettings, PayrollRecord
            TutorPayrollSettings.__table__.create(bind=db.engine, checkfirst=True)
            PayrollRecord.__table__.create(bind=db.engine, checkfirst=True)
        except Exception as e:
            db.session.rollback()
            print(f"Payroll table setup skipped: {e}", flush=True)
        # Google Sync is an additive integration. Ensure its two dedicated
        # tables exist even when production runs with AUTO_MIGRATE disabled;
        # otherwise opening the page fails on its first connection query.
        try:
            from .models import GoogleSyncConnection, GoogleSyncRow
            GoogleSyncConnection.__table__.create(bind=db.engine, checkfirst=True)
            GoogleSyncRow.__table__.create(bind=db.engine, checkfirst=True)
        except Exception as e:
            db.session.rollback()
            print(f"Google Sync table setup skipped: {e}", flush=True)
        # Run schema creation and migrations only for local sqlite or when explicitly enabled
        auto_migrate = app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite') or os.environ.get('AUTO_MIGRATE', '').lower() in ('1', 'true', 'yes')
        if auto_migrate:
            db.create_all()
            # Additive compatibility migration for account activation.
            try:
                db.session.execute(db.text('ALTER TABLE "user" ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE'))
                db.session.commit()
            except Exception:
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_renames
                migrate_renames()
                print("Migration migrate_renames completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_renames FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_company_names
                migrate_company_names()
                print("Migration migrate_company_names completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_company_names FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_photos_to_db
                n = migrate_photos_to_db()
                print(f"Migration migrate_photos_to_db completed OK ({n} photos)", flush=True)
            except Exception as e:
                print("Migration migrate_photos_to_db FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_schema_additions
                migrate_schema_additions()
                print("Migration migrate_schema_additions completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_schema_additions FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_exam_window_columns
                migrate_exam_window_columns()
                print("Migration migrate_exam_window_columns completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_exam_window_columns FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_leave_action_columns
                migrate_leave_action_columns()
                print("Migration migrate_leave_action_columns completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_leave_action_columns FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_leave_type_column
                migrate_leave_type_column()
                print("Migration migrate_leave_type_column completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_leave_type_column FAILED:", e, flush=True)

            try:
                from app.services.db_migration import migrate_fee_created_by_column
                migrate_fee_created_by_column()
                print("Migration migrate_fee_created_by_column completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_fee_created_by_column FAILED:", e, flush=True)

            try:
                from app.services.db_migration import migrate_fee_concession_column
                migrate_fee_concession_column()
                print("Migration migrate_fee_concession_column completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_fee_concession_column FAILED:", e, flush=True)
            try:
                from app.services.db_migration import migrate_fee_audit_columns
                migrate_fee_audit_columns()
            except Exception as e:
                print("Migration migrate_fee_audit_columns FAILED:", e, flush=True)

            try:
                from app.services.db_migration import migrate_indexes
                migrate_indexes()
                print("Migration migrate_indexes completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_indexes FAILED:", e, flush=True)

            try:
                from app.services.db_migration import migrate_agreed_dues_columns
                migrate_agreed_dues_columns()
                from app.services.db_migration import migrate_admission_discount_columns
                migrate_admission_discount_columns()
                print("Migration migrate_agreed_dues_columns completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_agreed_dues_columns FAILED:", e, flush=True)

            try:
                from app.services.db_migration import migrate_course_lifecycle_columns
                migrate_course_lifecycle_columns()
                from app.services.db_migration import migrate_monthly_billing_columns
                migrate_monthly_billing_columns()
                print("Migration migrate_course_lifecycle_columns completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_course_lifecycle_columns FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_attendance_provenance_column
                migrate_attendance_provenance_column()
            except Exception as e:
                print("Migration migrate_attendance_provenance_column FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_exam_status_column
                migrate_exam_status_column()
            except Exception as e:
                print("Migration migrate_exam_status_column FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_expense_student_id, migrate_expense_enhancements
                migrate_expense_student_id()
                print("Migration migrate_expense_student_id completed OK", flush=True)
                migrate_expense_enhancements()
                print("Migration migrate_expense_enhancements completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_expense_student_id FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_enquiry_course_nullable
                migrate_enquiry_course_nullable()
                print("Migration migrate_enquiry_course_nullable completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_enquiry_course_nullable FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_lifecycle_ack_table
                migrate_lifecycle_ack_table()
                print("Migration migrate_lifecycle_ack_table completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_lifecycle_ack_table FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_payroll_commission_breakdown_column
                migrate_payroll_commission_breakdown_column()
                print("Migration migrate_payroll_commission_breakdown_column completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_payroll_commission_breakdown_column FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_funding_batch2_columns
                migrate_funding_batch2_columns()
                print("Migration migrate_funding_batch2_columns completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_funding_batch2_columns FAILED:", e, flush=True)
                db.session.rollback()
            try:
                from app.services.db_migration import migrate_task_priority_and_category
                migrate_task_priority_and_category()
                print("Migration migrate_task_priority_and_category completed OK", flush=True)
            except Exception as e:
                print("Migration migrate_task_priority_and_category FAILED:", e, flush=True)
                db.session.rollback()
            try:
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_expense_date ON expense(expense_date)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_expense_category ON expense(category_id)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_fee_date ON fee_record(payment_date)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_fee_student ON fee_record(student_id)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_attendance_person_date ON attendance(person_type, person_id, date)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date)'))
                try:
                    # Dedup legacy race duplicates, then enforce uniqueness.
                    db.session.execute(db.text(
                        "DELETE FROM attendance WHERE id NOT IN ("
                        "SELECT MIN(id) FROM attendance "
                        "GROUP BY person_type, person_id, date)"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text(
                        'CREATE UNIQUE INDEX IF NOT EXISTS uq_attendance_person_date '
                        'ON attendance(person_type, person_id, date)'))
                except Exception:
                    db.session.rollback()
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_enquiry_status ON enquiry(status)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_enquiry_course ON enquiry(course_id)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_leave_user_status ON leave_request(user_id, status)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_leave_status ON leave_request(status)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)'))
                db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity_type, entity_id)'))
                try:
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_fee_payment_method ON fee_record(payment_method)'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_expense_payment_method ON expense(payment_method)'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_funding_method ON owner_funding(method)'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_payroll_payment_method ON payroll_record(payment_method)'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_fee_payment_method_low ON fee_record(lower(coalesce(payment_method, \'\')))'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_expense_payment_method_low ON expense(lower(coalesce(payment_method, \'\')))'))
                    db.session.execute(db.text('CREATE INDEX IF NOT EXISTS idx_funding_method_low ON owner_funding(lower(coalesce(method, \'\')))'))
                except Exception:
                    db.session.rollback()
                # Add payment_method column to expense table if missing
                try:
                    db.session.execute(db.text("ALTER TABLE expense ADD COLUMN payment_method VARCHAR(50) DEFAULT 'Cash'"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE payroll_record ADD COLUMN payment_method VARCHAR(50) DEFAULT 'Cash'"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE payroll_record ADD COLUMN commission_pct_used FLOAT DEFAULT 0"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE payroll_record ADD COLUMN commission_breakdown TEXT"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE student_courses ADD COLUMN status VARCHAR(20) DEFAULT 'Enrolled'"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE student_courses ADD COLUMN enrolled_on DATE"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE student_courses ADD COLUMN completed_on DATE"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE student_courses ADD COLUMN drop_reason VARCHAR(200)"))
                except Exception:
                    db.session.rollback()
                try:
                    # Backfill enrolled_on for rows predating the column or
                    # written before stamping existed; fall back to each
                    # student's enrollment date, else today. Idempotent.
                    db.session.execute(db.text(
                        "UPDATE student_courses SET enrolled_on = COALESCE("
                        "(SELECT enrollment_date FROM student "
                        "WHERE student.id = student_courses.student_id), "
                        "CURRENT_DATE) WHERE enrolled_on IS NULL"))
                except Exception:
                    db.session.rollback()
                try:
                    # Purge attendance rows orphaned by historical deletes
                    # (attendance.person_id has no FK). Idempotent.
                    db.session.execute(db.text(
                        "DELETE FROM attendance WHERE person_type = 'student' "
                        "AND person_id NOT IN (SELECT id FROM student)"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text(
                        "DELETE FROM attendance WHERE person_type = 'tutor' "
                        "AND person_id NOT IN (SELECT id FROM tutor)"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE student ADD COLUMN photo VARCHAR(255)"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE tutor ADD COLUMN photo VARCHAR(255)"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("ALTER TABLE enquiry ADD COLUMN follow_up_date DATE"))
                except Exception:
                    db.session.rollback()
                try:
                    db.session.execute(db.text("CREATE INDEX IF NOT EXISTS idx_enquiry_followup ON enquiry(follow_up_date)"))
                except Exception:
                    db.session.rollback()
                db.session.commit()
            except Exception:
                db.session.rollback()
            # Public IDs (STU/TUT) — add columns on legacy DBs and backfill existing rows
            try:
                from app.models import Student as _Student, Tutor as _Tutor
                for _tbl, _col in [('student', 'roll_no'), ('tutor', 'emp_code')]:
                    try:
                        db.session.execute(db.text(f"ALTER TABLE {_tbl} ADD COLUMN {_col} VARCHAR(20)"))
                        db.session.commit()
                    except Exception:
                        db.session.rollback()
                _n = 0
                for _s in _Student.query.filter(_Student.roll_no.is_(None)).order_by(_Student.id).all():
                    _n += 1
                    _s.roll_no = f'STU{_n:04d}'
                _n = 0
                for _t in _Tutor.query.filter(_Tutor.emp_code.is_(None)).order_by(_Tutor.id).all():
                    _n += 1
                    _t.emp_code = f'TUT{_n:04d}'
                db.session.commit()
            except Exception:
                db.session.rollback()
            # Reset PostgreSQL sequences on every startup so inserted IDs never collide
            if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
                from sqlalchemy import text
                from .models import (User, Course, Tutor, Student, ExpenseCategory,
                                      Expense, FeeRecord, Enquiry, Attendance,
                                      LeaveRequest, Exam, OwnerFunding)
                from .models import AuditLog
                for tbl, model_cls in [
                    ('user', User), ('course', Course), ('tutor', Tutor), ('student', Student),
                    ('expense_category', ExpenseCategory), ('expense', Expense),
                    ('fee_record', FeeRecord), ('enquiry', Enquiry), ('attendance', Attendance),
                    ('leave_request', LeaveRequest), ('exam', Exam),
                    ('owner_funding', OwnerFunding), ('audit_log', AuditLog),
                ]:
                    try:
                        max_id = db.session.query(db.func.max(model_cls.id)).scalar() or 0
                        db.session.execute(text(f"ALTER SEQUENCE {tbl}_id_seq RESTART WITH {max_id + 1}"))
                    except Exception:
                        db.session.rollback()
                db.session.commit()
        # Keep the audit sequence aligned even when production auto-migrations are disabled.
        # This repairs databases restored from backups whose PostgreSQL sequences lag IDs.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from sqlalchemy import inspect
                if inspect(db.engine).has_table('audit_log'):
                    db.session.execute(db.text("""
                        SELECT setval(
                            pg_get_serial_sequence('audit_log', 'id'),
                            COALESCE((SELECT MAX(id) FROM audit_log), 0) + 1,
                            false
                        )
                    """))
                    db.session.commit()
            except Exception as e:
                db.session.rollback()
                print('Failed to repair audit_log sequence:', e, file=sys.stderr)

        # In production, verify essential tables exist. If they don't, fail fast
        # with an explicit message so the platform (Render) shows a clear error
        # and operators can run the one-off migration job.
        if os.environ.get('FLASK_ENV') == 'production' and os.environ.get('AUTO_MIGRATE', '').lower() not in ('1', 'true', 'yes'):
            try:
                from sqlalchemy import inspect
                inspector = inspect(db.engine)
                required_tables = ['user', 'tutor', 'student', 'course', 'leave_request']
                missing = [t for t in required_tables if not inspector.has_table(t)]
                if missing:
                    msg = (f"ERROR: Database appears uninitialized in production. Missing tables: {missing}.\n"
                           "Run migrations with: python scripts/run_migrations.py --apply or set AUTO_MIGRATE=true temporarily.")
                    print(msg, file=sys.stderr)
                    sys.exit(1)
            except Exception as e:
                print('Failed to inspect database tables:', e, file=sys.stderr)
                sys.exit(1)

        # Keep exam window columns present even when production auto-migrations
        # are disabled. The ORM selects them, so legacy databases (e.g. Postgres
        # restored from a pre-feature backup) would otherwise 500 on every exam
        # page. The fix is additive and idempotent: two nullable columns.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_exam_window_columns
                migrate_exam_window_columns()
            except Exception as e:
                print('Failed to ensure exam.window columns:', e, file=sys.stderr)

            try:
                from app.services.db_migration import migrate_course_lifecycle_columns
                migrate_course_lifecycle_columns()
                from app.services.db_migration import migrate_monthly_billing_columns
                migrate_monthly_billing_columns()
            except Exception as e:
                print('Failed to ensure course lifecycle columns:', e, file=sys.stderr)
            try:
                from app.services.db_migration import migrate_attendance_provenance_column
                migrate_attendance_provenance_column()
            except Exception as e:
                print('Failed to ensure attendance provenance column:', e, file=sys.stderr)
            try:
                from app.services.db_migration import migrate_exam_status_column
                migrate_exam_status_column()
            except Exception as e:
                print('Failed to ensure exam status column:', e, file=sys.stderr)

        # Same self-heal for the leave-review action columns (approved_by /
        # actioned_at / remarks). The ORM selects them, so a legacy database
        # restored from a pre-feature backup would otherwise 500 on /leaves.
        # Additive and idempotent.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_leave_action_columns
                migrate_leave_action_columns()
            except Exception as e:
                print('Failed to ensure leave_request action columns:', e, file=sys.stderr)

        # Same self-heal for leave_request.leave_type.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_leave_type_column
                migrate_leave_type_column()
            except Exception as e:
                print('Failed to ensure leave_request.leave_type:', e, file=sys.stderr)

        # Same self-heal for fee_record.created_by (who collected the payment).
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_fee_created_by_column
                migrate_fee_created_by_column()
            except Exception as e:
                print('Failed to ensure fee_record.created_by:', e, file=sys.stderr)

        # Same self-heal for fee_record.concession (waiver counting as settled).
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_fee_concession_column
                migrate_fee_concession_column()
            except Exception as e:
                print('Failed to ensure fee_record.concession:', e, file=sys.stderr)
            try:
                from app.services.db_migration import migrate_fee_audit_columns
                migrate_fee_audit_columns()
            except Exception as e:
                print('Failed to ensure fee_record audit columns:', e, file=sys.stderr)

        # Same self-heal for the agreed-dues snapshot columns, which the dues
        # helper selects explicitly on legacy databases.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_agreed_dues_columns
                migrate_agreed_dues_columns()
                from app.services.db_migration import migrate_admission_discount_columns
                migrate_admission_discount_columns()
            except Exception as e:
                print('Failed to ensure agreed dues columns:', e, file=sys.stderr)

        # Same self-heal for expense.student_id (W3 refund link).
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_expense_student_id, migrate_expense_enhancements
                migrate_expense_student_id()
                migrate_expense_enhancements()
            except Exception as e:
                print('Failed to ensure expense.student_id:', e, file=sys.stderr)

        # Same self-heal for the lifecycle "reviewed" table (staff console).
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_lifecycle_ack_table
                migrate_lifecycle_ack_table()
            except Exception as e:
                print('Failed to ensure lifecycle_ack table:', e, file=sys.stderr)

        # Same self-heal for payroll_record.commission_breakdown (E1 detail).
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_payroll_commission_breakdown_column
                migrate_payroll_commission_breakdown_column()
            except Exception as e:
                print('Failed to ensure payroll_record.commission_breakdown:', e, file=sys.stderr)

        # Same self-heal for owner_funding.reference / investment_type (funding
        # batch 2). The ORM maps them, so a legacy database would otherwise 500
        # on the capital-injection page. Additive and idempotent.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from app.services.db_migration import migrate_funding_batch2_columns
                migrate_funding_batch2_columns()
            except Exception as e:
                print('Failed to ensure owner_funding.reference / investment_type:', e, file=sys.stderr)
            try:
                from app.services.db_migration import migrate_task_priority_and_category
                migrate_task_priority_and_category()
            except Exception as e:
                print('Failed to ensure task.priority / category:', e, file=sys.stderr)
            try:
                from app.services.db_migration import migrate_task_workflow_columns
                migrate_task_workflow_columns()
                from app.services.db_migration import migrate_task_enhancements
                migrate_task_enhancements()
            except Exception as e:
                print('Failed to ensure task workflow columns:', e, file=sys.stderr)

        # Phase 2 account activation column must be ensured even when the
        # broader production auto-migration switch is disabled. This is an
        # additive, idempotent compatibility migration for existing deploys.
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            try:
                from sqlalchemy import inspect
                inspector = inspect(db.engine)
                user_columns = {col['name'] for col in inspector.get_columns('user')}
                if 'is_active' not in user_columns:
                    db.session.execute(db.text('ALTER TABLE "user" ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE'))
                    db.session.commit()
            except Exception as e:
                db.session.rollback()
                print('Failed to ensure user.is_active:', e, file=sys.stderr)

        from app.audit import register_audit_events
        register_audit_events()
        from app.services.account_service import ensure_default_accounts, register_cache_invalidation
        register_cache_invalidation()
        ensure_default_accounts()

    @app.before_request
    def _set_audit_user():
        from flask_login import current_user
        from time import perf_counter
        g.audit_user = current_user if current_user.is_authenticated else None
        g.request_started_at = perf_counter()

    @app.after_request
    def _prevent_html_cache(resp):
        from time import perf_counter
        started = getattr(g, 'request_started_at', None)
        if started is not None:
            elapsed_ms = (perf_counter() - started) * 1000
            app.logger.info(
                'request method=%s path=%s status=%s elapsed_ms=%.1f htmx=%s',
                request.method, request.path, resp.status_code, elapsed_ms,
                request.headers.get('HX-Request', 'false')
            )
        if resp.content_type and resp.content_type.startswith('text/html'):
            resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, private'
            resp.headers['Pragma'] = 'no-cache'
            resp.headers['Expires'] = '0'
        return resp

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(500)
    def server_error(e):
        # When debugging locally, print the traceback to stderr to aid diagnosis.
        if app.debug:
            import traceback, sys
            traceback.print_exc()
        return render_template('errors/500.html'), 500

    # Auto-seed all sample data on first deploy (fresh database)
    # Skip auto-seeding in production environments
    if os.environ.get('FLASK_ENV') != 'production':
        with app.app_context():
            from init_db import seed_if_empty
            seed_if_empty()

    # Start the scheduler for daily backups (only in development)
    # Render uses cron jobs for scheduled tasks, not in-app scheduler
    if os.environ.get('FLASK_ENV') == 'development':
        from apscheduler.schedulers.background import BackgroundScheduler
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(scheduled_backup, 'cron', hour=2, minute=0)
        _scheduler.start()

    return app
