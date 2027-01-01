from django.db import migrations

def guard(apps, editor):
    if editor.connection.vendor=='postgresql':
        editor.execute("""
        CREATE FUNCTION standbuch_protect() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Standbuch: append-only journal';
        END; $$;
        CREATE TRIGGER protect_medicine BEFORE UPDATE OR DELETE ON standbuch_medicine
        FOR EACH ROW EXECUTE FUNCTION standbuch_protect();
        CREATE TRIGGER protect_release BEFORE UPDATE OR DELETE ON standbuch_clearance
        FOR EACH ROW EXECUTE FUNCTION standbuch_protect();
        CREATE TRIGGER protect_application BEFORE UPDATE OR DELETE ON standbuch_entry
        FOR EACH ROW WHEN (OLD.kind IN ('medicine','treatment')) EXECUTE FUNCTION standbuch_protect();
        """)

def undo(apps,editor):
    if editor.connection.vendor=='postgresql':
        editor.execute("DROP FUNCTION standbuch_protect() CASCADE")

class Migration(migrations.Migration):
    dependencies=[("standbuch","0006_medicine")]
    operations=[migrations.RunPython(guard,undo)]
