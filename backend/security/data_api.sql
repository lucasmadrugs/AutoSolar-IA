-- Perfil de isolamento para homologação dedicada. Não faz parte do startup.
-- Executar em transação, após as migrations. Exige public exclusivo da aplicação,
-- Storage de teste e serviço que não dependa da dispensa de RLS do proprietário.
DO $isolation$
DECLARE
    target regclass;
BEGIN
    IF EXISTS (SELECT FROM storage.buckets WHERE public IS NOT FALSE) THEN
        RAISE EXCEPTION 'Bucket público incompatível com o perfil privado';
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('anon', 'authenticated')
               AND (rolsuper OR rolbypassrls OR pg_has_role(oid, 'autosolar_tenant', 'MEMBER'))) THEN
        RAISE EXCEPTION 'Papel da Data API com privilégios incompatíveis';
    END IF;

    REVOKE CREATE ON SCHEMA public FROM PUBLIC, anon, authenticated;
    REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated;
    REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated;
    REVOKE EXECUTE ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated;
    REVOKE ALL ON storage.objects, storage.buckets FROM PUBLIC, anon, authenticated;

    FOR target IN
        SELECT oid::regclass FROM pg_class WHERE relkind IN ('r', 'p')
        AND (relnamespace = 'public'::regnamespace
             OR oid IN ('storage.objects'::regclass, 'storage.buckets'::regclass))
    LOOP
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', target);
        EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', target);
        -- Defesa adicional mesmo com uma política permissiva ou novo GRANT.
        EXECUTE format('DROP POLICY IF EXISTS autosolar_no_data_api ON %s', target);
        EXECUTE format('CREATE POLICY autosolar_no_data_api ON %s AS RESTRICTIVE
                        TO anon, authenticated USING (false) WITH CHECK (false)', target);
    END LOOP;
END
$isolation$;
