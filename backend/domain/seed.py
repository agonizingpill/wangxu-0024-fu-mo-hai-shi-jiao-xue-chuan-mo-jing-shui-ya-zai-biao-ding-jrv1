"""Set up North Pier's hull, teaching pools and measured pocket references."""

HULL = "NP-TRAINER"
PAIRED_LOADS = ((200, 0), (0, 200), (300, 400), (500, 200), (400, 650), (700, 700))


def seed(conn):
    conn.execute(
        """
        INSERT INTO model_hulls(code,model_name,socket,pocket_limit,target_fore_mm,target_aft_mm)
        VALUES ('NP-TRAINER','北栈教学一号','round',1000,49.2,50.8),
               ('NP-TRIMMER','北栈教学二号','round',1000,49.2,50.8)
        ON CONFLICT (code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO basin_pools(code,room) VALUES ('NORTH-POOL','北栈海事实训室主池'),
               ('WEST-POOL','北栈海事实训室西池')
        ON CONFLICT (code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO ballast_packs(code,socket,mass_g) VALUES ('NP-A600','round',600), ('NP-B700','round',700),
               ('NP-C450','round',450), ('NP-D820','round',820), ('SLOT-700','slot',700)
        ON CONFLICT (code) DO NOTHING
        """
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO calibration_pairs(reference,hull,fore_g,aft_g,fore_gain_mm,aft_gain_mm)
            VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (reference) DO NOTHING
            """,
            [
                (f"{model}-C{index}", model, a, b, (8 * a + 2 * b) / 1000, (2 * a + 8 * b) / 1000)
                for model in (HULL, "NP-TRIMMER") for index, (a, b) in enumerate(PAIRED_LOADS, 1)
            ],
        )
