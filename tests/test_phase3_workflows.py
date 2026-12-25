from datetime import date

from app.extensions import db
from app.models import Course, Enquiry, Student, Attendance, FeeRecord, student_courses


def test_enquiry_conversion_enrolls_with_agreed_fee_snapshot(admin_client, app):
    with app.app_context():
        course = Course.query.filter_by(code='PY').one()
        expected_fee = course.fees
        lead = Enquiry(
            student_name='Workflow Conversion', email='workflow@guha.test',
            phone='9000000701', course_id=course.id, status='New',
        )
        db.session.add(lead)
        db.session.commit()
        lead_id = lead.id

    response = admin_client.post(f'/enquiries/convert/{lead_id}',
                                 headers={'X-Requested-With': 'XMLHttpRequest'})

    assert response.status_code == 201
    with app.app_context():
        lead = Enquiry.query.get(lead_id)
        student = Student.query.filter_by(email='workflow@guha.test').one()
        enrollment = db.session.query(student_courses).filter_by(
            student_id=student.id, course_id=lead.course_id,
        ).one()
        assert lead.status == 'Converted'
        assert lead.converted_student_id == student.id
        assert enrollment.status == 'Enrolled'
        assert enrollment.enrolled_on is not None
        assert enrollment.agreed_fee == expected_fee


def test_archived_enquiry_cannot_be_converted(admin_client, app):
    with app.app_context():
        lead = Enquiry(
            student_name='Archived Workflow', email='archived@guha.test',
            phone='9000000702', status='Archived',
        )
        db.session.add(lead)
        db.session.commit()
        lead_id = lead.id

    response = admin_client.post(f'/enquiries/convert/{lead_id}',
                                 headers={'X-Requested-With': 'XMLHttpRequest'})

    assert response.status_code == 409
    with app.app_context():
        assert Enquiry.query.get(lead_id).status == 'Archived'
        assert Student.query.filter_by(email='archived@guha.test').first() is None


def test_tutor_attendance_cannot_mark_inactive_student(staff_client, app):
    with app.app_context():
        student = Student.query.filter_by(email='student@guha.test').one()
        student.status = 'Inactive'
        student_id = student.id
        db.session.commit()

    single = staff_client.post('/api/attendance/mark', json={
        'person_type': 'student', 'person_id': student_id, 'status': 'Present',
    })
    bulk = staff_client.post('/api/attendance/bulk-mark', json={
        'items': [{'person_type': 'student', 'person_id': student_id}],
        'status': 'Present',
    })

    assert single.status_code == 403
    assert bulk.status_code == 403
    with app.app_context():
        assert Attendance.query.filter_by(
            person_type='student', person_id=student_id, date=date.today(),
        ).first() is None


def test_voided_fee_is_immutable_and_not_listed_as_active_payment(admin_client, app):
    with app.app_context():
        student_id = Student.query.filter_by(email='student@guha.test').one().id
    created = admin_client.post('/fees', data={
        'student_id': str(student_id), 'amount_paid': '500',
        'payment_date': date.today().isoformat(), 'payment_method': 'Cash',
        'remarks': 'Phase 3 lifecycle test',
    })
    assert created.status_code == 302
    with app.app_context():
        fee_id = FeeRecord.query.filter_by(student_id=student_id).order_by(FeeRecord.id.desc()).first().id

    voided = admin_client.post(f'/fees/delete/{fee_id}', data={'reason': 'Duplicate entry'})
    assert voided.status_code == 302
    edit = admin_client.post(f'/fees/edit/{fee_id}', data={
        'student_id': str(student_id), 'amount_paid': '700',
        'payment_date': date.today().isoformat(), 'payment_method': 'Cash',
        'remarks': 'attempted edit after void',
    })
    repeated_void = admin_client.post(f'/fees/delete/{fee_id}')

    assert edit.status_code == 302
    assert repeated_void.status_code == 302
    with app.app_context():
        fee = FeeRecord.query.get(fee_id)
        assert fee.status == 'Voided'
        assert fee.amount_paid == 500
        assert fee.void_reason == 'Duplicate entry'
    assert 'Phase 3 lifecycle test' not in admin_client.get('/fees').data.decode()
