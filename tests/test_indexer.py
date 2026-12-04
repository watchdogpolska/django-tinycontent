import pytest
from django.test import override_settings

from tinycontent.indexer import TinyContentIndexer
from tinycontent.models import TinyContent, TinyContentUsage


def _templates_setting(template_dir):
    return [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [str(template_dir)],
            "APP_DIRS": False,
        }
    ]


@pytest.mark.django_db
def test_build_autocreates_missing_reference(tmp_path):
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        result = TinyContentIndexer.build()

    content = TinyContent.objects.get(name="welcome")
    assert content.content == ""
    assert content.active is False
    assert content.autocreated is True
    assert content.title == "Welcome"
    assert result.created == ["welcome"]
    assert result.usages_recorded == 1

    usage = TinyContentUsage.objects.get(content=content)
    assert usage.template_path == str(tmp_path / "page.html")
    assert usage.line_number == 1


@pytest.mark.django_db
def test_build_records_multi_arg_and_multiple_usages(tmp_path):
    (tmp_path / "a.html").write_text(
        "line one\n{% tinycontent 'foo' 'bar' %}fallback{% endtinycontent %}\n"
    )
    (tmp_path / "b.html").write_text("{% tinycontent_simple 'foo:bar' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        result = TinyContentIndexer.build()

    content = TinyContent.objects.get(name="foo:bar")
    assert result.usages_recorded == 2
    assert TinyContentUsage.objects.filter(content=content).count() == 2


@pytest.mark.django_db
def test_build_skips_dynamic_names_and_warns(tmp_path):
    (tmp_path / "page.html").write_text("{% tinycontent_simple page.slug %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        result = TinyContentIndexer.build()

    assert not TinyContent.objects.exists()
    assert result.usages_recorded == 0
    assert len(result.warnings) == 1
    assert "page.html:1" in result.warnings[0]


@pytest.mark.django_db
def test_build_is_idempotent_rebuild_from_scratch(tmp_path):
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()
        TinyContentIndexer.build()

    assert TinyContent.objects.filter(name="welcome").count() == 1
    assert TinyContentUsage.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("autocreated", [True, False])
def test_build_deactivates_unused_rows(tmp_path, autocreated):
    content = TinyContent.objects.create(
        name="stale", content="Hello", active=True, autocreated=autocreated
    )
    (tmp_path / "page.html").write_text("no tags here\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()

    content.refresh_from_db()
    assert content.active is False


@pytest.mark.django_db
def test_build_keeps_used_row_with_content_active(tmp_path):
    content = TinyContent.objects.create(name="welcome", content="Hi", active=True)
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()

    content.refresh_from_db()
    assert content.active is True


@pytest.mark.django_db
@pytest.mark.parametrize("autocreated", [True, False])
def test_build_reactivates_used_row_with_content(tmp_path, autocreated):
    content = TinyContent.objects.create(
        name="welcome", content="Hi", active=False, autocreated=autocreated
    )
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()

    content.refresh_from_db()
    assert content.active is True


@pytest.mark.django_db
def test_build_does_not_reactivate_used_row_without_content(tmp_path):
    content = TinyContent.objects.create(
        name="welcome", content="", active=False, autocreated=True
    )
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()

    content.refresh_from_db()
    assert content.active is False


@pytest.mark.django_db
def test_build_leaves_used_blank_row_active_flag_alone(tmp_path):
    # A used-but-blank row isn't forced inactive either; only "no usages"
    # deactivates.
    content = TinyContent.objects.create(name="welcome", content="", active=True)
    (tmp_path / "page.html").write_text("{% tinycontent_simple 'welcome' %}\n")

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        TinyContentIndexer.build()

    content.refresh_from_db()
    assert content.active is True


@pytest.mark.django_db
def test_build_deactivates_then_reactivates_when_usage_returns(tmp_path):
    content = TinyContent.objects.create(name="welcome", content="Hi", active=True)
    page = tmp_path / "page.html"

    with override_settings(TEMPLATES=_templates_setting(tmp_path)):
        page.write_text("no tags here\n")
        TinyContentIndexer.build()
        content.refresh_from_db()
        assert content.active is False

        page.write_text("{% tinycontent_simple 'welcome' %}\n")
        TinyContentIndexer.build()
        content.refresh_from_db()
        assert content.active is True
