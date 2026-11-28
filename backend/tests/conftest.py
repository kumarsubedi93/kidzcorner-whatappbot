import pytest

from app import create_app
from app.cli import seed
from app.config import TestConfig
from app.extensions import db
from app.kidzcorner.client import school_cache
from app.models import School, Staff


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        seed(app)
        school_cache.invalidate()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def sunrise(app):
    return School.query.filter_by(name="Sunrise Primary School").first()


@pytest.fixture()
def green(app):
    return School.query.filter_by(name="Green Valley Academy").first()


@pytest.fixture()
def always_open(app, sunrise, green):
    hours = {d: [["00:00", "23:59"]] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    for s in (sunrise, green):
        s.office_hours = hours
    db.session.commit()
    school_cache.invalidate()


def admin_headers(staff=None):
    h = {"Authorization": "Bearer test-admin-token"}
    if staff is not None:
        h["X-Acting-Staff"] = staff.id
    return h


def staff_named(name):
    return Staff.query.filter_by(name=name).first()
