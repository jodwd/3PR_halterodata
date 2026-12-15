import sqlite3 as sql
import pandas as pd
import math
import os
import csv
import functools, traceback
from pathlib import Path
import fastparquet



#Recalcul de l'IWF par année (permet de recalculer correctement les minimes)
def sinclair_history(total, pdc, sexe, annee):
    print(total)

    if annee<2023:
        if sexe == 'M':
            a = 0.751945030
            b = 175.508
        else:
            a = 0.783497476
            b = 153.655
    if annee>=2023:
        if sexe == 'M':
            a = 0.722762521
            b = 193.609
        else:
            a = 0.787004341
            b = 153.757
    res = total*(10**(a*((math.log10(pdc/b))**2)))
    return res;

#Recalcul du total par mouvement
def _n(v):
    if v is None:
        return 0
    if isinstance(v, str):
        v = v.strip().replace(',', '.')
        if not v:
            return 0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0

def resultat(mvmt1, mvmt2, mvmt3):
    m1, m2, m3 = _n(mvmt1), _n(mvmt2), _n(mvmt3)
    return m3 if m3 > 0 else m2 if m2 > 0 else m1 if m1 > 0 else 0;

#Recalcul du total par mouvement pour les U10/U13
def resultatU13(mvmt1, mvmt2, mvmt3):
    m1, m2, m3 = _n(mvmt1), _n(mvmt2), _n(mvmt3)
    if m2 > 0 and m3 > 0:
        return m2 + m3
    elif m1 > 0 and m3 > 0:
        return m1 + m3
    elif m1 > 0 and m2 > 0:
        return m1 + m2
    return 0;

#Catégorie d'âge master
def cate_master(annee_naissance, annee_saison):
    an, sa = _n(annee_naissance), _n(annee_saison)
    if an <= 0 or sa <= 0:
        return ''
    diff = int(sa) - int(an)
    if diff < 35:
        return ''
    return '80' if diff >= 80 else str(5 * math.floor(diff / 5));


def cate_poids(cate, saison):
    if saison >= 2026:
        cate_poids_index = cate.index(' ', cate.index(' '))+2
    else:
        cate_poids_index = (cate.rfind(' ')-len(cate)+3)
    res = cate[cate_poids_index:]
    if res == "":
        res="U10"
    return res;

def cate_age(cate):
    cate = (cate or '').replace('\xa0', ' ')
    if not cate:
        return ''
    if cate[0] in ('M', 'W') or cate[:6] == 'SENIOR':
        return 'SEN'
    return cate[:cate.find(' ')] if ' ' in cate else cate


def main_code():
    try:
        #Connection à la base SQLite
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "python", "pages", "dataltero.db")
        conn = sql.connect(database=db_path)
        cur = conn.cursor()

        dirname = os.path.dirname(__file__)

        path_csv = os.path.join(dirname, './haltero_data_full.csv')
        with open(path_csv, 'r', newline='', encoding='utf-8') as file:
            content = file.read()
            modified_content = content.replace('Nom,Competition,Club,NAT,P.C.,1,2,3,ARR,1,2,3', 'Nom_prenom,Competition,Club,NAT,P.C.,Arr1,Arr2,Arr3,Arr,EpJ1,EpJ2,EpJ3')
            modified_content = modified_content.replace('ë', 'e') #Cas de doublon prénoms avec e / ë

        with open(path_csv, 'w', newline='', encoding='utf-8') as file:
            file.write(modified_content)

        df = pd.read_csv(path_csv, sep=',')
        df.columns = df.columns.str.strip()
        df.to_sql("df", conn, if_exists="replace")

        path_csv_old = os.path.join(dirname, './haltero_data_full_historical_data.csv')
        df_old = pd.read_csv(path_csv_old, sep=',')
        df_old.columns = df_old.columns.str.strip()
        df_old.to_sql("df_old", conn, if_exists="replace")


        cur.execute("DROP TABLE IF EXISTS haltero_data_full")
        ##create the table
        conn.execute("""
         create table if not exists haltero_data_full as
            select Nom,"Date Naissance",Licence,Nom_prenom,Competition,Club,NAT,"P.C.",Arr1,Arr2,Arr3,Arr,EpJ1,EpJ2,EpJ3,"EP-J",TOTAL,Série,Catégorie,IWF from df
                union all
            select Nom,"Date Naissance",Licence,Nom_prenom,Competition,Club,NAT,"P.C.",Arr1,Arr2,Arr3,Arr,EpJ1,EpJ2,EpJ3,"EP-J",TOTAL,Série,Catégorie,IWF from df_old
        """)

        #nettoyage data manuel
        cur.execute("DROP TABLE IF EXISTS INFOS_CLUBS")
        cur.execute("DROP TABLE IF EXISTS CLUB_ALIAS")
        cur.execute("DROP TABLE IF EXISTS MINIMA_INT")

        #données annuaire des clubs FFHM
        path_csv = os.path.join(dirname, './manual_data/info_clubs.csv')
        df_ic_ffhm = pd.read_csv(path_csv, sep=';', encoding='utf-8')
        df_ic_ffhm.columns = df_ic_ffhm.columns.str.strip()
        df_ic_ffhm.to_sql("df_ic_ffhm", conn, if_exists="replace")

        #données maintenues manuellement
        path_csv2 = os.path.join(dirname, './manual_data/club_notfound.csv')
        df_ic_manual = pd.read_csv(path_csv2, sep=';')
        df_ic_manual.columns = df_ic_manual.columns.str.strip()
        df_ic_manual.to_sql("df_ic_manual", conn, if_exists="replace")

        #alias des clubs qui ont eu plusieurs noms
        path_csv3 = os.path.join(dirname, './manual_data/club_alias.csv')
        df_ic_alias = pd.read_csv(path_csv3, sep=';')
        df_ic_alias.columns = df_ic_alias.columns.str.strip()
        df_ic_alias.to_sql("df_ic_alias", conn, if_exists="replace")

        #alias des clubs qui ont eu plusieurs noms
        path_csv3 = os.path.join(dirname, './manual_data/minima_int.csv')
        df_min_int = pd.read_csv(path_csv3, sep=';')
        df_min_int.columns = df_min_int.columns.str.strip()
        df_min_int.to_sql("df_min_int", conn, if_exists="replace")

        ##Table manuelle uniquement
        conn.execute("""
            create table if not exists info_clubs as
            select * from df_ic_manual
           """)

        ##Alias des clubs
        conn.execute("""
            create table if not exists club_alias as
            select * from df_ic_alias
           """)

        ##Minima Internationaux
        conn.execute("""
            create table if not exists minima_int as
            select * from df_min_int
           """)


        #Suppression des tables pour cleaning
        cur.execute("DROP TABLE IF EXISTS CLUB")
        cur.execute("DROP TABLE IF EXISTS COMPET")
        cur.execute("DROP TABLE IF EXISTS ATHLETE")
        cur.execute("DROP TABLE IF EXISTS COMPET_ATHLETE")
        cur.execute("DROP TABLE IF EXISTS ATHLETE_PR")
        cur.execute("DROP TABLE IF EXISTS ATHLETES")
        cur.execute("DROP TABLE IF EXISTS COMPET")
        cur.execute("DROP TABLE IF EXISTS ATHLETES_SIMILAIRES")
        cur.execute("DROP TABLE IF EXISTS df")

        #Tables des rapports
        cur.execute("DROP TABLE IF EXISTS REPORT_ATHLETES")
        cur.execute("DROP TABLE IF EXISTS REPORT_CLUB")
        cur.execute("DROP TABLE IF EXISTS REPORT_CLUB_RANG")
        cur.execute("DROP TABLE IF EXISTS REPORT_CLUB_LIGUE_RANG")
        cur.execute("DROP TABLE IF EXISTS REPORT_LISTINGS")
        cur.execute("DROP TABLE IF EXISTS REPORT_EDF")
        cur.execute("DROP TABLE IF EXISTS REPORT_CLUB_AGE")
        cur.execute("DROP TABLE IF EXISTS REPORT_CLUB_AGE_LIGUE")
        cur.execute("DROP TABLE IF EXISTS REPORT_ANNIV")
        cur.execute("DROP TABLE IF EXISTS REPORT_QUIZZ")

        #Création des fonctions
        conn.create_function("mvmt_resultat", 3 , resultat)
        conn.create_function("mvmt_resultatU13", 3 , resultatU13)
        conn.create_function("coeff_sinclair", 4 , sinclair_history)
        conn.create_function("categorie_master", 2 , cate_master)
        conn.create_function("categorie_poids", 2 , cate_poids)
        conn.create_function("categorie_age", 1 , cate_age)

        for res in cur.execute(
            """select * from minima_int"""):
            print(res)

        #TABLE CLUB
        for res in cur.execute(
            """ CREATE table CLUB as 
                SELECT distinct
                    case when ca.ClubAncienNom is not null
                        then ca.ClubNouveauNom
                        else dc.Club
                    end                 as "Club"
                ,   dc.Ligue      
                ,   ic.nom              as "Salle"
                ,   ic.adresse_1        as "Adresse1"
                ,   ic.adresse_2        as "Adresse2"
                ,   cast(
                        cast(ic.code_postal as int)
                    as varchar)         as "CodePostal"
                ,   ic.ville            as "Ville"
                ,   ic.tel              as "Tel"
                ,   ic.latitude         as "Latitude"
                ,   ic.longitude        as "Longitude"
                ,   ic.nom_club         as "NomClub"
                ,   ic.nom_court_club   as "NomCourtClub"
                ,   ic.url_fiche_club   as "URLFicheClub"
                
                from (
                      select
                         case when ca.ClubAncienNom is not null then ca.ClubNouveauNom else dat.Club end as Club
                    ,    substr(dat.Competition, 1, instr(dat.Competition, ' ')-1) as Ligue
                    ,    count(1)
                    ,    row_number() over(partition by case when ca.ClubAncienNom is not null then ca.ClubNouveauNom else dat.Club
                                                              end  order by count(1) desc) as row_num
                    FROM haltero_data_full dat
                    left join club_alias ca
                        on ca.ClubAncienNom = dat.Club
                        group by Club,  substr(Competition, 1, instr(Competition, ' ')-1)
                        ORDER BY Club, count(1) desc) as dc         
                left join info_clubs ic
                    on ic.nom_club = dc.Club
                left join club_alias ca
                    on ca.ClubAncienNom = dc.Club
                where dc.row_num=1
                    """):
            print(res)

        for res in cur.execute(
            """ CREATE table COMPET as
                SELECT distinct
                hfd.Competition                  as "NomCompetition"
            ,   substr(substr(hfd.Competition, instr(hfd.Competition, '-')+2, length(hfd.Competition)-instr(hfd.Competition, '-')), 1,
                    length(substr(hfd.Competition, instr(hfd.Competition, '-')+2, length(hfd.Competition)-instr(hfd.Competition, '-')))-15) as "NomCompetitionCourt"
            ,   substr(hfd.Competition, 1, 3)    as "LigueCompetition"
            ,   dat."DateCompet"
            ,   dat."AnneeCompet" 
            ,   dat."MoisCompet"
            ,   dat."AnneeMois"
            ,  '' as  "SemaineCompet"
            ,   strftime('%Y', date(dat."DateCompet", '-8 months')) || '-' || strftime('%Y', date(dat."DateCompet", '+4 months')) as "Saison"
            ,   cast(strftime('%Y', date(dat."DateCompet", '+4 months')) as Integer) as "SaisonAnnee"
                   
                   FROM haltero_data_full as hfd
                   LEFT JOIN (SELECT
                        Competition
                   ,    substr(Competition, length(Competition)-3,4) || '-' ||
                        case substr(Competition,
                            length(Competition)-7,3)
                                when 'Jan' then '01'
                                when 'Fév' then '02'
                                when 'Mar' then '03'
                                when 'Avr' then '04'
                                when 'Mai' then '05'
                                when 'Jui' then '06'
                                when 'Jul' then '07'
                                when 'Aoû' then '08'
                                when 'Sep' then '09'
                                when 'Oct' then '10'
                                when 'Nov' then '11'
                                when 'Déc' then '12'
                              end  || '-' ||
                            substr(Competition, length(Competition)-10,2) as "DateCompet"
                    ,   substr(Competition, length(Competition)-3,4) as "AnneeCompet" 
                    ,   case substr(Competition,
                        length(Competition)-7,3)
                            when 'Jan' then '01'
                            when 'Fév' then '02'
                            when 'Mar' then '03'
                            when 'Avr' then '04'
                            when 'Mai' then '05'
                            when 'Jui' then '06'
                            when 'Jul' then '07'
                            when 'Aoû' then '08'
                            when 'Sep' then '09'
                            when 'Oct' then '10'
                            when 'Nov' then '11'
                            when 'Déc' then '12'
                          end as "MoisCompet"
                    ,   substr(Competition, length(Competition)-3,4) 
                        || '-' ||
                        case substr(Competition,
                            length(Competition)-7,3)
                                when 'Jan' then '01'
                                when 'Fév' then '02'
                                when 'Mar' then '03'
                                when 'Avr' then '04'
                                when 'Mai' then '05'
                                when 'Jui' then '06'
                                when 'Jul' then '07'
                                when 'Aoû' then '08'
                                when 'Sep' then '09'
                                when 'Oct' then '10'
                                when 'Nov' then '11'
                                when 'Déc' then '12'
                              end as "AnneeMois"
                    ,  '' as  "SemaineCompet"
                        FROM haltero_data_full) as dat
                        on dat.Competition = hfd.Competition
                   """):
            print(res)


        #Table athlète
        # Conversion du numéro de licence pour les athlètes en doublon (càd nom + date naissance identique = plusieurs licences)
        # Licence max remplacée par licence min
        for res in cur.execute(
            """ CREATE table ATHLETE as
                select
                    dat.Nom 
                        || case when athl_dup.cnt_dup>1 
                           then ' (' || athl_dup.an_naiss || ')'
                           else ''
                           end                          as "Nom"
                ,   dat."Date Naissance"                as "DateNaissance"
                ,   substr(dat."Date Naissance" , 7, 4) as "AnNaissance"
                ,   substr(dat."Date Naissance", 7,4) || '-' ||
                    substr(dat."Date Naissance", 4,2) || '-' ||
                    substr(dat."Date Naissance", 1,2)   as "DateNaissanceFormat"
                ,   dat.Nom || dat."Date Naissance"     as "AthleteID"
                ,   dat.Licence                         as "Licence"
                ,   nat.NAT                             as "Nationalite"    
                ,   case when nat.NAT='FR' then 'FR'
                        else 'Non-FR' end               as "NationaliteFR"           
                ,   ach."MondeSEN"                      as "MondeSEN"                 
                ,   ach."MondeU20"                      as "MondeU20"          
                ,   ach."MondeU17"                      as "MondeU17"       
                ,   ach."MondeMasters"                  as "MondeMasters"               
                ,   ach."EuropeSEN"                     as "EuropeSEN"                 
                ,   ach."EuropeU23"                     as "EuropeU23"               
                ,   ach."EuropeU20"                     as "EuropeU20"          
                ,   ach."EuropeU17"                     as "EuropeU17"       
                ,   ach."EuropeMasters"                 as "EuropeMasters"
                ,   ach."FranceElite"                   as "FranceElite"
                ,   ach."GrandPrixFederal"              as "GrandPrixFederal"
                ,   ach."TropheeNationalU13"            as "TropheeNationalU13"
                ,   case 
                        when "NbCompet">=100 then 100
                        when "NbCompet">=50 then 50 end as "NbCompet"
                ,   ach."Nb6sur6"                       as "Nb6sur6"
                ,   ach."Nb2sur6DerniereBarre"          as "Nb2sur6DerniereBarre"
                ,   ach."NbBulles"                      as "NbBulles"
                ,   ach."NbDoublesBulles"               as "NbDoublesBulles"
                
                from (SELECT distinct Nom, "Date Naissance", max(Licence) as Licence from haltero_data_full group by Nom, "Date Naissance") as dat
                left join (Select distinct Licence,
                                case when
                                    NAT in ('FR','RE','NC') then "FR"
                                    else NAT end as NAT,
                                "Date Competition",
                                ROW_NUMBER() OVER (
                                    PARTITION BY Licence, "Date Competition"
                                    ORDER BY "Date Competition" DESC
                                ) as row_num
                         from haltero_data_full
                         order by Licence, "Date Competition" desc) as nat
                         on nat.licence = dat.licence
                         and nat.row_num=1
                left join (select distinct dat.Nom, dat."An Naissance" as an_naiss, sum(dup.cnt) as cnt_dup
                          from (select distinct Nom, substr("Date Naissance", 7, 4) as "An Naissance" from haltero_data_full) as dat
                          left join (select distinct Nom, substr("Date Naissance", 7, 4) as an_naiss, 1 as cnt
                            from haltero_data_full ) as dup
                                on dup.Nom = dat.Nom
                           group by dat.Nom, dat."An Naissance") as athl_dup
                                on athl_dup.Nom = dat.Nom
                                and athL_dup.an_naiss = substr(dat."Date Naissance", 7, 4)
                left join
                    (select distinct  Nom || "Date Naissance" as "AthleteID",
                        sum(case when Competition like '%Monde%' and (upper(Competition) not like '%ASTER%' and Competition not like '%U17%' and Competition not like '%U20%' and Competition not like '%Junior%')
                            then 1 else 0 end) as "MondeSEN",
                        sum(case when Competition like '%Monde%' and (Competition like '%U20%' or Competition like '%Junior%')
                            then 1 else 0 end) as "MondeU20",
                        sum(case when Competition like '%Monde%' and Competition like '%U17%'
                            then 1 else 0 end) as "MondeU17",
                        sum(case when Competition like '%Monde%' and Competition like '%aster%'
                            then 1 else 0 end) as "MondeMasters",
                        sum(case when Competition like '%Europe%' and (upper(Competition) not like '%ASTER%' and Competition not like '%U17%' and Competition not like '%European%' and Competition not like '%U20%' and Competition not like '%Junior%' and Competition not like '%U23%')
                            then 1 else 0 end) as "EuropeSEN",
                        sum(case when Competition like '%Europe%' and (Competition like '%U23%')
                            then 1 else 0 end) as "EuropeU23",
                        sum(case when Competition like '%Europe%' and (Competition like '%U20%' or Competition like '%Junior%')
                            then 1 else 0 end) as "EuropeU20",
                        sum(case when Competition like '%Europe%' and Competition like '%U17%'
                            then 1 else 0 end) as "EuropeU17",
                        sum(case when Competition like '%Europe%' and upper(Competition) like '%ASTER%'
                            then 1 else 0 end) as "EuropeMasters",
                        sum(case when Competition like '%France%' and upper(Competition) like '%ELITE%'
                            then 1 else 0 end) as "FranceElite",
                        sum(case when Competition like '%Grand Prix Fédéral%' or Competition like '%GP Fédéral%'
                            then 1 else 0 end) as "GrandPrixFederal",
                        sum(case when Competition like '%Trophée des Minimes%' or Competition like '%Trophée Nat%'
                            then 1 else 0 end) as "TropheeNationalU13",
                        count(1)               as "NbCompet",
                        sum(case when Arr1>0 and Arr2>0 and Arr3>0
                                 and  EpJ1>0 and Epj2>0 and Epj3>0
                                 then 1 else 0 end) as "Nb6sur6",
                        sum(case when Arr1<=0 and Arr2<=0 and Arr3>0
                                 and  EpJ1<=0 and Epj2<=0 and Epj3>0
                                 then 1 else 0 end) as "Nb2sur6DerniereBarre",
                        sum(case when
                                 mvmt_resultat(dat.Arr1, dat.Arr2, dat.Arr3)=0 or 
                                 mvmt_resultat(dat.EpJ1, dat.EpJ2, dat.EpJ3)=0
                                 then 1 else 0 end) as "NbBulles",
                        sum(case when
                                 mvmt_resultat(dat.Arr1, dat.Arr2, dat.Arr3)=0 and 
                                 dat.Arr1+dat.Arr2+dat.Arr3<>0 and
                                 mvmt_resultat(dat.EpJ1, dat.EpJ2, dat.EpJ3)=0 and 
                                 dat.EpJ1+dat.EpJ2+dat.EpJ3<>0  
                                 then 1 else 0 end) as "NbDoublesBulles"

                        from haltero_data_full as dat
                        group by Nom || "Date Naissance"
                        ) as ach
                            on ach."AthleteID" = dat.Nom || dat."Date Naissance" 
                group by dat.nom, dat."Date Naissance"
                   """):
            print(res)


        # Table Compétition Athlète
        # Un athlète peut théoriquement changer de club durant la saison donc le club de l'athlète est rattaché à la compétition
        #CREATE table COMPET_ATHLETE as
        for res in cur.execute(
            """ CREATE table COMPET_ATHLETE as
                    select distinct
                        dat.Licence                                         as "CATLicence"
                    ,   dat.Competition                                     as "CATNomCompetition"
                    ,   case when ca.ClubAncienNom is not null
                            then ca.ClubNouveauNom
                            else dat.Club
                        end                                                 as "CATClub"
                    ,   dat.Nom || dat."Date Naissance"                     as "AthleteID"
                    ,   cast(replace(dat."P.C.", ',' , '.') as decimal)     as "PoidsDeCorps"
                    ,   dat.Arr1                                            as "Arr1"
                    ,   case when Arr1>0 then True
                             when Arr1<0 then False
                             else null end                                  as "Arr1_OK"
                    ,   dat.Arr2                                            as "Arr2"
                    ,   case when Arr2>0 then True
                             when Arr2<0 then False
                             else null end                                  as "Arr2_OK"
                    ,   dat.Arr3                                            as "Arr3"
                    ,   case when Arr3>0 then True
                             when Arr3<0 then False
                             else null end                                  as "Arr3_OK"
                    ,   cast(mvmt_resultat(dat.Arr1, dat.Arr2, dat.Arr3) as integer)         as "Arrache"
                    ,   cast(mvmt_resultatU13(dat.Arr1, dat.Arr2, dat.Arr3) as integer)      as "ArracheU13"
                    ,   case when dat.Arr1>0 then 'O' else 'X' end ||
                        case when dat.Arr2>0 then 'O' else 'X' end ||
                        case when dat.Arr3>0 then 'O' else 'X' end          as "Arrache_OK_KO"
                    ,   dat.EpJ1                                            as "EpJ1"
                    ,   case when EpJ1>0 then True
                             when EpJ1<0 then False
                             else null end                                  as "EpJ1_OK"
                    ,   dat.EpJ2                                            as "EpJ2"
                    ,   case when EpJ2>0 then True
                             when EpJ2<0 then False
                             else null end                                  as "EpJ2_OK"
                    ,   dat.EpJ3                                            as "EpJ3"
                    ,   case when EpJ3>0 then True
                             when EpJ3<0 then False
                             else null end                                  as "EpJ3_OK"   
                    ,   cast(mvmt_resultat(dat.EpJ1, dat.EpJ2, dat.EpJ3) as integer)         as "EpJete"
                    ,   cast(mvmt_resultatU13(dat.EpJ1, dat.EpJ2, dat.EpJ3) as integer)      as "EpJeteU13"
                    ,   case when dat.EpJ1>0 then 'O' else 'X' end ||
                        case when dat.EpJ2>0 then 'O' else 'X' end ||
                        case when dat.EpJ3>0 then 'O' else 'X' end          as "EpJete_OK_KO"
                    ,   case when dat.Arr1>0 then 'O' else 'X' end ||
                        case when dat.Arr2>0 then 'O' else 'X' end ||
                        case when dat.Arr3>0 then 'O' else 'X' end ||
                        case when dat.EpJ1>0 then 'O' else 'X' end ||
                        case when dat.EpJ2>0 then 'O' else 'X' end ||
                        case when dat.EpJ3>0 then 'O' else 'X' end          as "Essais_OK_KO"
                    ,   cast(mvmt_resultat(dat.Arr1, dat.Arr2, dat.Arr3) +
                        mvmt_resultat(dat.EpJ1, dat.EpJ2, dat.EpJ3) as integer)         as "PoidsTotal"
                    ,   cast(mvmt_resultatU13(dat.Arr1, dat.Arr2, dat.Arr3) +
                        mvmt_resultatU13(dat.EpJ1, dat.EpJ2, dat.EpJ3) as integer)      as "TotalU13"
                    ,   coeff_sinclair(
                                mvmt_resultat(dat.Arr1, dat.Arr2, dat.Arr3) + mvmt_resultat(dat.EpJ1, dat.EpJ2, dat.EpJ3)
                            ,   cast(replace(dat."P.C.", ',' , '.') as decimal)
                            ,   case when
                                dat.Catégorie like '%F%'
                                       then 'F'
                                       else 'M'
                                   end
                           ,   cast(comp."SaisonAnnee" as Integer))                          as "IWF_Calcul"
                    ,   coeff_sinclair(
                                mvmt_resultatU13(dat.Arr1, dat.Arr2, dat.Arr3) + mvmt_resultatU13(dat.EpJ1, dat.EpJ2, dat.EpJ3)
                            ,   cast(replace(dat."P.C.", ',' , '.') as decimal)
                            ,   case when
                                dat.Catégorie like '%F%'
                                       then 'F'
                                       else 'M'
                                   end
                           ,   cast(comp."SaisonAnnee" as Integer))                          as "IWF_CalculU13"
                    ,   dat.Série                                                            as "Serie"
                    ,   case dat.Série
                            when 'OLY' then 1
                            when 'INT A' then 2
                            when 'INT B' then 3
                            when 'NAT' then 4
                            when 'FED' then 5
                            when 'IRG' then 6
                            when 'REG' then 7
                            when 'DPT' then 8
                            when 'DEB' then 9
                            when 'MONDE' then 10
                            when 'EUROPE' then 11
                            when 'FRANCE' then 12
                            when 'REGION' then 13
                            when 'N.C.' then 999
                            else 99
                         end                                                                 as "RangSerie"
                    ,   categorie_poids(dat.Catégorie, comp."SaisonAnnee")                   as "CatePoids"
                    ,   categorie_age(dat.Catégorie)                                         as "CateAge"
                    ,   categorie_master(substr(ath."DateNaissance", 7, 4)
                                        , comp."SaisonAnnee")                                as "CateMaster"
                    
                    
                    ,   replace(dat.Catégorie, cast('\xa0' as text), ' ')                    as "Categorie"               
                    ,   dat.IWF
                    ,   case when dat.Catégorie like '%F%' then 'F' else 'M' end             as "Sexe"
                    
                        from haltero_data_full as dat
                        left join COMPET as comp
                            on comp.NomCompetition = dat.competition
                        left join ATHLETE as ath
                            on ath."AthleteID" = dat.Nom || dat."Date Naissance"
                        left join club_alias ca
                            on ca.ClubAncienNom = dat.Club                   
                   """):
            print(res)

        for res in cur.execute(
                """ CREATE table ATHLETE_PR as
                    select
                        dat.Nom || dat."Date Naissance"  as "AthleteID"
                    ,   comp.SaisonAnnee
                    ,   pra."MaxIWF" as "MaxIWF"
                    ,   max(cat."IWF_Calcul") as "MaxIWFSaison"
                    
                        from haltero_data_full as dat
                        left join COMPET as comp
                            on comp.NomCompetition = dat.competition
                        left join COMPET_ATHLETE as cat
                            on cat."AthleteID" = (dat.Nom || dat."Date Naissance")
                            and cat.CATNomCompetition = comp.NomCompetition
                        left join (select
                            dat.Nom || dat."Date Naissance"  as "AthleteID"
                        ,   max(cat."IWF_Calcul") as "MaxIWF"
                        
                            from haltero_data_full as dat
                            left join COMPET_ATHLETE as cat
                                on cat."AthleteID" = (dat.Nom || dat."Date Naissance")
                            group by dat.Nom || dat."Date Naissance") as pra
                            on pra."AthleteID" = dat.Nom || dat."Date Naissance" 
                            
                        group by dat.Nom || dat."Date Naissance" 
                             ,   comp.SaisonAnnee
                             ,   pra."MaxIWF"
                       """):
            print(res)

        cur.execute("DROP TABLE IF EXISTS haltero_data_full")


        #tables for reports
        #athletes
        cur.execute(
            """CREATE table REPORT_ATHLETES as 
            SELECT distinct ath.Nom, ath.DateNaissance as "Né le"
              , substr(cmp."NomCompetitionCourt", 1, 64) as "Competition", cat."PoidsDeCorps" as "PdC", clb.Club
              , cmp.AnneeMois as "Mois", cmp.SaisonAnnee, cmp.MoisCompet, cmp.DateCompet as "Date", cat.Sexe
              , cat.Arr1, cat.Arr2, cat.Arr3, cat.Arrache as "Arr", cat.Epj1, cat.Epj2, cat.Epj3, cat.EpJete as "EpJ"
              , cat.Serie as "Série", cat.Categorie as "Catégorie", cat.PoidsTotal as "Total", cat.IWF_Calcul as "IWF"             
              ,   ath."MondeSEN",    ath."MondeU20",    ath."MondeU17",    ath."MondeMasters"               
              ,   ath."EuropeSEN",   ath."EuropeU23",   ath."EuropeU20",   ath."EuropeU17",   ath."EuropeMasters"   
              ,   ath."FranceElite",   ath."GrandPrixFederal",   ath."TropheeNationalU13"     
              ,   ath."NbCompet",   ath."Nb6sur6",   ath."Nb2sur6DerniereBarre",   ath."NbBulles",   ath."NbDoublesBulles"
              FROM ATHLETE as ath 
              LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
              LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
              LEFT JOIN CLUB as clb on clb.Club = cat.CATClub""")

        #club
        cur.execute(
            """create table REPORT_CLUB as
                    SELECT * FROM
                        (SELECT distinct
                            ath.Nom             as "Nom"
                        ,   clb.Club            as "Club"
                        ,   clb.Ligue           as "Ligue"
                        ,   clb.Longitude       as "lon"
                        ,   clb.Latitude        as "lat"
                        ,   clb.CodePostal      as "CodePostal"
                        ,   clb.Ville           as "Ville"
                        ,   clb.Salle           as "Salle"
                        ,   clb.Adresse1        as "Adresse1"
                        ,   clb.Adresse2        as "Adresse2"
                        ,   cat."Sexe"          as "Sexe"
                        ,   cat.Arrache         as "Arr"
                        ,   cat.ArracheU13      as "ArrU13"
                        ,   cat.EpJete          as "EpJ"
                        ,   cat.EpJeteU13       as "EpJU13"
                        ,   cat.PoidsTotal      as "Tot"
                        ,   cat.PoidsDeCorps    as "PdC"
                        ,   cat.IWF_Calcul      as "IWF"   
                        ,   apr.SaisonAnnee     as "SaisonAnnee"
                        ,   apr.MaxIWFSaison    as "IWF Max"
                        ,   cat.Serie           as "Serie"
                        ,   cat.RangSerie       as "RangSerie"
                        ,   row_number() over(partition by ath.Nom, apr."SaisonAnnee" order by cat.IWF_Calcul desc) as "RowNum"
                        ,   row_number() over(partition by ath.Nom, apr."SaisonAnnee", cat.CatePoids
                                              order by cat.PoidsTotal desc) as "RowNumMaxCateTotal"
                      FROM ATHLETE as ath 
                      LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
                      LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                      LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                      LEFT JOIN ATHLETE_PR as apr on apr.AthleteID = ath.AthleteID and apr.SaisonAnnee = cmp.SaisonAnnee)
                  """

        )

        #club_rang
        cur.execute(
            """create table REPORT_CLUB_RANG as
            SELECT
            cmp.SaisonAnnee             as "Saison", clb.club,
            CASE
                WHEN cat."CateAge" IN ('U10','U13') THEN 'U10/U13'
                WHEN cat."CateAge" IN ('U15','U17') THEN 'U15/U17'
                WHEN cat."CateAge" = 'U20' THEN 'U20'
                ELSE 'SEN'
            END                          as "CateAge",
            rclb.row_num_nb_part         as "RangPartClubCateAge",
            rclb.row_num_nb_athl         as "RangAthlClubCateAge",
            COUNT(1)                     as "NbPart",
            COUNT(DISTINCT ath.Nom)      as "NbAthl"
            FROM ATHLETE as ath 
            LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
            LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
            LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
            LEFT JOIN 
            (SELECT
                cmp.SaisonAnnee             as "Saison",
                clb.Club,
                CASE cat."CateAge" 
                    WHEN 'U10' THEN 'U10/U13'
                    WHEN 'U13' THEN 'U10/U13'
                    WHEN 'U15' THEN 'U15/U17'
                    WHEN 'U17' THEN 'U15/U17'
                    WHEN 'U20' THEN 'U20'
                    ELSE 'SEN'
                END                         as "CateAge",
                COUNT(1)                    as "Nb_Part",
                COUNT(DISTINCT ath.Nom)     as "Nb_Athl",
                ROW_NUMBER() OVER (PARTITION BY cmp.SaisonAnnee,
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END
                    ORDER BY COUNT(1) DESC) as row_num_nb_part,
                ROW_NUMBER() OVER (PARTITION BY cmp.SaisonAnnee,
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END
                    ORDER BY COUNT(DISTINCT ath.Nom) DESC) as row_num_nb_athl
                FROM ATHLETE as ath 
                LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID = ath.AthleteID 
                LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                GROUP BY cmp.SaisonAnnee, clb.club, 
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END) as rclb
            ON rclb.Saison = cmp.SaisonAnnee
            AND rclb.Club = clb.Club
            AND rclb.CateAge = CASE cat."CateAge" 
                WHEN 'U10' THEN 'U10/U13'
                WHEN 'U13' THEN 'U10/U13'
                WHEN 'U15' THEN 'U15/U17'
                WHEN 'U17' THEN 'U15/U17'
                WHEN 'U20' THEN 'U20'
                ELSE 'SEN'
            END
            GROUP BY cmp.SaisonAnnee, clb.club,
                CASE
                    WHEN cat."CateAge" IN ('U10','U13') THEN 'U10/U13'
                    WHEN cat."CateAge" IN ('U15','U17') THEN 'U15/U17'
                    WHEN cat."CateAge" = 'U20' THEN 'U20'
                    ELSE 'SEN'
                END
                  """)

        # ligue_rang
        cur.execute(
            """create table REPORT_CLUB_LIGUE_RANG as
            SELECT
            cmp.SaisonAnnee             as "Saison", clb.ligue,
            CASE
                WHEN cat."CateAge" IN ('U10','U13') THEN 'U10/U13'
                WHEN cat."CateAge" IN ('U15','U17') THEN 'U15/U17'
                WHEN cat."CateAge" = 'U20' THEN 'U20'
                ELSE 'SEN'
            END                          as "CateAge",
            rclb.row_num_nb_part         as "RangPartClubCateAge",
            rclb.row_num_nb_athl         as "RangAthlClubCateAge",
            COUNT(1)                     as "NbPart",
            COUNT(DISTINCT ath.Nom)      as "NbAthl"
            FROM ATHLETE as ath 
            LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
            LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
            LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
            LEFT JOIN 
            (SELECT
                cmp.SaisonAnnee             as "Saison",
                clb.Ligue                   as "Ligue",
                CASE cat."CateAge" 
                    WHEN 'U10' THEN 'U10/U13'
                    WHEN 'U13' THEN 'U10/U13'
                    WHEN 'U15' THEN 'U15/U17'
                    WHEN 'U17' THEN 'U15/U17'
                    WHEN 'U20' THEN 'U20'
                    ELSE 'SEN'
                END                           as "CateAge",
                COUNT(1)     as "Nb_Part",
                COUNT(DISTINCT ath.Nom)      as "Nb_Athl",
                ROW_NUMBER() OVER (PARTITION BY cmp.SaisonAnnee,
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END
                    ORDER BY COUNT(1) DESC) as row_num_nb_part,
                ROW_NUMBER() OVER (PARTITION BY cmp.SaisonAnnee,
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END
                    ORDER BY COUNT(DISTINCT ath.Nom) DESC) as row_num_nb_athl
                FROM ATHLETE as ath 
                LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
                LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                GROUP BY cmp.SaisonAnnee, clb.ligue, 
                    CASE cat."CateAge" 
                        WHEN 'U10' THEN 'U10/U13'
                        WHEN 'U13' THEN 'U10/U13'
                        WHEN 'U15' THEN 'U15/U17'
                        WHEN 'U17' THEN 'U15/U17'
                        WHEN 'U20' THEN 'U20'
                        ELSE 'SEN'
                    END) as rclb
            ON rclb.Saison = cmp.SaisonAnnee
            AND rclb.Ligue = clb.Ligue
            AND rclb.CateAge = CASE cat."CateAge" 
                WHEN 'U10' THEN 'U10/U13'
                WHEN 'U13' THEN 'U10/U13'
                WHEN 'U15' THEN 'U15/U17'
                WHEN 'U17' THEN 'U15/U17'
                WHEN 'U20' THEN 'U20'
                ELSE 'SEN'
            END
            GROUP BY cmp.SaisonAnnee, clb.ligue,
                CASE
                    WHEN cat."CateAge" IN ('U10','U13') THEN 'U10/U13'
                    WHEN cat."CateAge" IN ('U15','U17') THEN 'U15/U17'
                    WHEN cat."CateAge" = 'U20' THEN 'U20'
                    ELSE 'SEN'
                END
                  """)

        #listing
        cur.execute(
            """create table REPORT_LISTINGS as
                    SELECT * FROM
                        (SELECT distinct
                            ath.Nom                         as "Nom"
                        ,   ath.AnNaissance                 as "Né en"
                        ,   ath."Nationalite"               as "Nat"
                        ,   ath."NationaliteFR"             as "Nationalite"
                        ,   clb.Club                        as "Club"
                        ,   clb.Ligue                       as "Ligue"
                        ,   cat."Sexe"                      as "Sexe"
                        ,   cat."Serie"                     as "Serie"
                        ,   cat.RangSerie                   as "RangSerie"
                        ,   cat."CatePoids"                 as "CatePoids"
                        ,   cat."CateAge"                   as "CateAge"
                        ,   cat."CateMaster"                as "CateMaster"
                        ,   cat.Arrache                     as "Arr"
                        ,   cat.EpJete                      as "EpJ"
                        ,   cat.PoidsTotal                  as "Total"
                        ,   cat.TotalU13                    as "Tot U13"
                        ,   cat.PoidsDeCorps                as "PdC"
                        ,   cat.IWF_Calcul                  as "IWF"
                        ,   cat.IWF_CalculU13               as "IWF U13"
                        ,   ' ' || cmp.NomCompetitionCourt  as "Compet"
                        ,   cmp.DateCompet                  as "Date"
                        ,   apr.SaisonAnnee                 as "SaisonAnnee"
                        ,   apr.MaxIWFSaison                as "IWF Max Saison"
                        ,   apr.MaxIWF                      as "IWF Max"
                        ,   row_number() over(partition by ath.Nom, apr."SaisonAnnee", cat.CatePoids
                                              order by cat.PoidsTotal desc)
                                                            as "RowNumMaxCateTotal"
                        ,   row_number() over(partition by ath.Nom, apr."SaisonAnnee"
                                              order by cat.IWF_Calcul desc)
                                                            as "RowNumMaxSaison"
                      FROM ATHLETE as ath 
                      LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
                      LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                      LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                      LEFT JOIN ATHLETE_PR as apr on apr.AthleteID = ath.AthleteID and apr.SaisonAnnee = cmp.SaisonAnnee)
                  """)

        # selection nationale
        cur.execute(
            """create table REPORT_EDF as
                SELECT * FROM
                    (SELECT distinct
                        ath.Nom                         as "Nom"
                    ,   ath.AnNaissance                 as "Né en"
                    ,   clb.Club                        as "Club"
                    ,   clb.Ligue                       as "Ligue"
                    ,   cat."Sexe"                      as "Sexe"
                    ,   cat."Serie"                     as "Serie"
                    ,   cat.RangSerie                   as "RangSerie"
                    ,   cat."CatePoids"                 as "CatePoids"
                    ,   cat."CateAge"                   as "CateAge"
                    ,   cat.Arrache                     as "Arr"
                    ,   cat.EpJete                      as "EpJ"
                    ,   cat.PoidsTotal                  as "Total"
                    ,   cat.PoidsDeCorps                as "PdC"
                    ,   cat.IWF_Calcul                  as "IWF"
                    ,   ' ' || cmp.NomCompetitionCourt  as "Compet"
                    ,   cmp.DateCompet                  as "Date"
                    ,   cmp.SaisonAnnee                 as "SaisonAnnee"
                    ,   mi.Age                          as "Classe"
                    ,   mi.CatePoids                    as "Cate"        
                    ,   mi.SaisonAnnee                  as "Saison Int"
                    ,   case when mi.MinMonde<999
                            then mi.MinMonde
                            else mi.minEurope
                        end                             as "Minima"
                    ,   case when (mi.MinMonde-10)<=(mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) +
                                                 mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)) 
                            then replace('Monde+' || cast(cast(mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) + mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)-mi.MinMonde as int) as varchar) , '+-', '-')
                            when (mi.MinEurope-10)<=(mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) +
                                                    mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)) 
                            then replace('Europe+' || cast(cast(mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) + mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)-mi.MinEurope as int) as varchar), '+-', '-')
                            else null
                        end                             as "Perf"
       
                  FROM ATHLETE as ath 
                  LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
                  LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                  LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                      
                  left join minima_int mi
                        on mi.Sexe = case when cat.Sexe like '%F%' then 'F' else 'M' end
                        and ath.Nationalite='FR'
                        and mi.DateMin<=cmp."DateCompet"
                        and mi.DateMax>=cmp."DateCompet"
                        and mi.DecalageAnMax>=(mi.SaisonAnnee-ath.AnNaissance)
                        and mi.DecalageAnMin<=(mi.SaisonAnnee-ath.AnNaissance) 
                        and mi.PoidsMin <= cat.PoidsDeCorps
                        and mi.PoidsMax >= cat.PoidsDeCorps
                        and (mi.MinMonde-10<=mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) +
                                             mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)  
                        or  mi.MinEurope-10<=mvmt_resultat(cat.Arr1, cat.Arr2, cat.Arr3) +
                                             mvmt_resultat(cat.EpJ1, cat.EpJ2, cat.EpJ3)) 
                 where mi.SaisonAnnee>0
                    )
                  """)

        cur.execute(
            """create table REPORT_CLUB_AGE as
                SELECT cmp.SaisonAnnee as "Saison", clb.club, ath.Nom, count(clb.club) as "Nb Compet" 
                             , max(cat.Arrache) as "Max Arr", max(cat.EpJete) as "Max EpJ", max(cat.PoidsTotal) as "Max Tot"
                             , max(round(cat.IWF_Calcul,3)) as "IWF Max"
                             , CASE 
                                    WHEN cat."CateAge" = 'U10' THEN 'U10'
                                    WHEN cat."CateAge" = 'U13' THEN 'U13'
                                    WHEN cat."CateAge" = 'U15' THEN 'U15'
                                    WHEN cat."CateAge" = 'U17' THEN 'U17'
                                    WHEN cat."CateAge" = 'U20' THEN 'U20'
                                    ELSE 'SEN'
                                END as "CateAge"
                            , atr.AthlRang as "Classement Fr"
                              FROM ATHLETE as ath
                              LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID
                              LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                              LEFT JOIN CLUB as clb on clb.Club = cat.CATClub

                              LEFT JOIN (
                                    select
                                        cmp.SaisonAnnee
                                      , ath.Nom
                                      , cat.Sexe
                                      , CASE 
                                            WHEN cat."CateAge" = 'U10' THEN 'U10'
                                            WHEN cat."CateAge" = 'U13' THEN 'U13'
                                            WHEN cat."CateAge" = 'U15' THEN 'U15'
                                            WHEN cat."CateAge" = 'U17' THEN 'U17'
                                            WHEN cat."CateAge" = 'U20' THEN 'U20'
                                            ELSE 'SEN'
                                        END as "CateAge"
                                      , max(round(cat.IWF_Calcul,3)) as "IWF"
                                      , row_number() over(partition by cmp."SaisonAnnee", cat.Sexe,
                                              CASE WHEN cat."CateAge" = 'U10' THEN 'U10' WHEN cat."CateAge" = 'U13' THEN 'U13' WHEN cat."CateAge" = 'U15' THEN 'U15' WHEN cat."CateAge" = 'U17' THEN 'U17'
                                              WHEN cat."CateAge" = 'U20' THEN 'U20' ELSE 'SEN' END
                                      order by max(round(cat.IWF_Calcul,3)) desc) as "AthlRang"

                                      FROM ATHLETE as ath
                                      LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID
                                      LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                                      group by cmp.SaisonAnnee, ath.Nom) as atr
                                        on atr.Nom = ath.Nom
                                        and atr.SaisonAnnee = cmp.SaisonAnnee

                              group by cmp.SaisonAnnee, clb.club, ath.Nom, atr.AthlRang,
                                CASE WHEN cat."CateAge" = 'U10' THEN 'U10' WHEN cat."CateAge" = 'U13' THEN 'U13' WHEN cat."CateAge" = 'U15' THEN 'U15' WHEN cat."CateAge" = 'U17' THEN 'U17'
                                    WHEN cat."CateAge" = 'U20' THEN 'U20' ELSE 'SEN' END"""
                    )

        cur.execute(
            """create table REPORT_CLUB_AGE_LIGUE as
                SELECT cmp.SaisonAnnee as "Saison", clb.ligue, ath.Nom, count(clb.club) as "Nb Compet" 
                             , max(cat.Arrache) as "Max Arr", max(cat.EpJete) as "Max EpJ", max(cat.PoidsTotal) as "Max Tot"
                             , max(round(cat.IWF_Calcul,3)) as "IWF Max"
                             , CASE 
                                    WHEN cat."CateAge" = 'U10' THEN 'U10'
                                    WHEN cat."CateAge" = 'U13' THEN 'U13'
                                    WHEN cat."CateAge" = 'U15' THEN 'U15'
                                    WHEN cat."CateAge" = 'U17' THEN 'U17'
                                    WHEN cat."CateAge" = 'U20' THEN 'U20'
                                    ELSE 'SEN'
                                END as "CateAge"
                            , atr.AthlRang as "Classement Fr"
                              FROM ATHLETE as ath
                              LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID
                              LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                              LEFT JOIN CLUB as clb on clb.Club = cat.CATClub

                              LEFT JOIN (
                                    select
                                        cmp.SaisonAnnee
                                      , ath.Nom
                                      , cat.Sexe
                                      , CASE 
                                            WHEN cat."CateAge" = 'U10' THEN 'U10'
                                            WHEN cat."CateAge" = 'U13' THEN 'U13'
                                            WHEN cat."CateAge" = 'U15' THEN 'U15'
                                            WHEN cat."CateAge" = 'U17' THEN 'U17'
                                            WHEN cat."CateAge" = 'U20' THEN 'U20'
                                            ELSE 'SEN'
                                        END as "CateAge"
                                      , max(round(cat.IWF_Calcul,3)) as "IWF"
                                      , row_number() over(partition by cmp."SaisonAnnee", cat.Sexe,
                                              CASE WHEN cat."CateAge" = 'U10' THEN 'U10' WHEN cat."CateAge" = 'U13' THEN 'U13' WHEN cat."CateAge" = 'U15' THEN 'U15' WHEN cat."CateAge" = 'U17' THEN 'U17'
                                              WHEN cat."CateAge" = 'U20' THEN 'U20' ELSE 'SEN' END
                                      order by max(round(cat.IWF_Calcul,3)) desc) as "AthlRang"

                                      FROM ATHLETE as ath
                                      LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID
                                      LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
                                      group by cmp.SaisonAnnee, ath.Nom) as atr
                                        on atr.Nom = ath.Nom
                                        and atr.SaisonAnnee = cmp.SaisonAnnee

                              group by cmp.SaisonAnnee, clb.ligue, ath.Nom, atr.AthlRang,
                                CASE WHEN cat."CateAge" = 'U10' THEN 'U10' WHEN cat."CateAge" = 'U13' THEN 'U13' WHEN cat."CateAge" = 'U15' THEN 'U15' WHEN cat."CateAge" = 'U17' THEN 'U17'
                                    WHEN cat."CateAge" = 'U20' THEN 'U20' ELSE 'SEN' END"""
                    )


        cur.execute(
            """create table REPORT_ANNIV as
                    SELECT DISTINCT
                                ath.Nom || ' (' || Cast((JulianDay(DATETIME('now')) - JulianDay(DATETIME(substr(ath."DateNaissance",7,4)
                                || '-' || substr(ath."DateNaissance",4,2) || '-' || substr(ath."DateNaissance",1,2)))) / 365 AS Integer) || ' ans)' AS "AthlAnniv"
                            FROM
                                ATHLETE as ath
                                LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID = ath.AthleteID
                                LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition
                                LEFT JOIN ATHLETE_PR apr on apr."AthleteID" = (ath.Nom || ath."DateNaissance")
                                                          and apr.SaisonAnnee = cmp.SaisonAnnee
                            WHERE substr(DateNaissance, 1, 5) = substr(DATETIME('now'), 9,2) || '/' || substr(DATETIME('now'), 6 ,2)
                                AND (cmp.SaisonAnnee = cast(substr(DATE('now', '-8 months'),1,4) as Integer)
                                OR  cmp.SaisonAnnee = cast(substr(DATE('now', '+4 months'),1,4) as Integer))

                            ORDER BY
                                (case when cat.Sexe='F' then 1.5 else 1 end)* apr."MaxIWFSaison" DESC"""
                    )

        #Quizz
        cur.execute("""
        CREATE TABLE REPORT_QUIZZ AS
        SELECT SaisonAnnee, Sexe, CateAge, Nom
        FROM (
            SELECT
                cmp.SaisonAnnee        AS SaisonAnnee,
                cat.Sexe               AS Sexe,
                cat.CateAge            AS CateAge,
                ath.Nom                AS Nom,
                MAX(apr.MaxIWFSaison)  AS Score,
                0                      AS Bloc
            FROM ATHLETE AS ath
            LEFT JOIN COMPET_ATHLETE AS cat ON cat.AthleteID = ath.AthleteID
            LEFT JOIN COMPET         AS cmp ON cmp.NomCompetition = cat.CATNomCompetition
            LEFT JOIN ATHLETE_PR     AS apr ON apr.AthleteID = ath.AthleteID
            WHERE ath.Nationalite = 'FR'
            GROUP BY cmp.SaisonAnnee, cat.Sexe, cat.CateAge, ath.Nom

            UNION ALL

            SELECT
                9999,
                cat.Sexe,
                cat.CateAge,
                ath.Nom,
                MAX(apr.MaxIWF),
                1
            FROM ATHLETE AS ath
            LEFT JOIN COMPET_ATHLETE AS cat ON cat.AthleteID = ath.AthleteID
            LEFT JOIN ATHLETE_PR     AS apr ON apr.AthleteID = ath.AthleteID
            WHERE ath.Nationalite = 'FR'
            GROUP BY cat.Sexe, cat.CateAge, ath.Nom
        )
        ORDER BY Bloc, SaisonAnnee, Sexe, CateAge, Score DESC
        """)

        #Athltes Similaires
        cur.execute("""create table ATHLETES_SIMILAIRES as
                              SELECT * FROM (
                                  SELECT
                                      AtlNom as "AthlNom"
                                  ,   ROW_NUMBER() OVER (PARTITION BY rng.AtlNom ORDER BY rng.FinalScore DESC) as "Rang"
                                  ,   rng.Nom as "AthlSim"
                                  ,   rng.Club
                                  ,   rng.AnNaissance as "Naissance"
                                  ,   round(rng.MaxIWF, 1) as "Max IWF"
                                  ,   rng.MaxTotal as "Total"
        
                                   FROM (
                                      SELECT
                                          ath.nom
                                      ,	cast(substr(ath."DateNaissanceFormat",1,4) as Integer)  as "AnNaissance"
                                      ,	mxa.MaxIWF		        as "MaxIWF"
                                      ,	mxa.MaxTotal		    as "MaxTotal"
                                      ,   cla.Club
                                      ,	cla.Latitude
                                      ,   cla.Longitude
                                      ,	atl.NOM			        as "AtlNom"
                                      ,   atl.Club                as "AtlClub"
                                      ,	atl.AnNaissance			as "AtlAnNaissance"
                                      ,	atl.MaxIWF				as "AtlMaxIWF"
                                      ,	atl.MaxTotal			as "AtlMaxTotal"
                                      ,    cast(1.5 - NULLIF(
                                              ACOS(
                                                  SIN(RADIANS(atl.latitude)) * SIN(RADIANS(cla.latitude)) +
                                                  COS(RADIANS(atl.latitude)) * COS(RADIANS(cla.latitude)) * COS(RADIANS(atl.longitude - cla.longitude))
                                              ) * 6371,
                                              0
                                          ) / 1000 as float)
                                          * cast(case when atl.MaxIWF < mxa.MaxIWF
                                          then
                                              atl.MaxIWF / mxa.MaxIWF
                                          else
                                              mxa.MaxIWF / atl.MaxIWF
                                          end as float)
                                          * cast(case when atl.MaxTotal < mxa.MaxTotal
                                          then
                                              cast(atl.MaxTotal as float) / cast(mxa.MaxTotal as float)
                                          else
                                              cast(mxa.MaxTotal as float) / cast(atl.MaxTotal as float)
                                          end as float)
                                          * (0.7+POWER(1 - (ABS(cast(substr(ath."DateNaissanceFormat",1,4) as Float) - cast(atl.AnNaissance as Float)) / 80),
                                              CASE WHEN cast(atl.AnNaissance as Float)>strftime('%Y', date('now', '-14 years')) THEN 6
                                                   WHEN cast(atl.AnNaissance as Float)>strftime('%Y', date('now', '-20 years')) THEN 4
                                                   WHEN cast(atl.AnNaissance as Float)>strftime('%Y', date('now', '-35  years')) THEN 2 ELSE 1 END)/(1/0.7))
                                              as "FinalScore"
        
                                      FROM ATHLETE as ath
                                      LEFT JOIN
                                          (select
                                              cat.AthleteID
                                           ,  cat.Sexe
                                           ,	max(cat.IWF_Calcul)		as "MaxIWF"
                                           ,	max(cat.PoidsTotal)		as "MaxTotal"
                                           from COMPET_ATHLETE as cat
                                           LEFT JOIN COMPET as cmp
                                              on cmp.NomCompetition = cat.CATNomCompetition
                                           LEFT JOIN
                                              (	SELECT DISTINCT
                                                      cmp.SaisonAnnee
                                                  FROM COMPET cmp
                                                  WHERE cmp.SaisonAnnee = strftime('%Y', date('now', '+4 months'))
                                                  OR	  cmp.SaisonAnnee = strftime('%Y', date('now', '-8 months'))
                                              ) as cms
                                                  on cms.SaisonAnnee = cmp.SaisonAnnee
                                           where cms.SaisonAnnee is not null
                                           group by cat.AthleteID
                                          ) as mxa
                                          on mxa.AthleteID = ath.AthleteID
                                      LEFT JOIN
                                          (	SELECT
                                                  ath.AthleteID
                                              ,   clb.Club
                                              ,	clb.Latitude
                                              ,   clb.Longitude
                                              ,   ROW_NUMBER() OVER (PARTITION BY ath.AthleteID ORDER BY cmp.DateCompet DESC) as row_num
                                              FROM ATHLETE as ath
                                              LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID = ath.AthleteID
                                              LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition
                                              LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
                                              where cmp.SaisonAnnee in (strftime('%Y', date('now', '+4 months')), strftime('%Y', date('now', '-8 months')))
                                          ) as cla
                                          on cla.AthleteID = ath.AthleteID
        
                                      LEFT JOIN
                                          (SELECT DISTINCT
                                              ath.Nom
                                          ,   cla.Sexe
                                          ,   ath.AthleteID
                                          ,   cla.Club
                                          ,	cast(substr(ath."DateNaissanceFormat",1,4) as Integer)	as "AnNaissance"
                                          ,	mxa.MaxIWF
                                          ,	mxa.MaxTotal
                                          ,	cla.latitude
                                          ,   cla.longitude
                                          FROM ATHLETE as ath
                                          LEFT JOIN
                                              (	SELECT
                                                      ath.AthleteID
                                                  ,   cat.Sexe
                                                  ,   clb.Club
                                                  ,	clb.Latitude
                                                  ,   clb.Longitude
                                                  ,   ROW_NUMBER() OVER (PARTITION BY ath.AthleteID ORDER BY cmp.DateCompet DESC) as row_num
                                                  FROM ATHLETE as ath
                                                  LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID
                                                  LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition
                                                  LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
        
                                              ) as cla
                                              on cla.AthleteID = ath.AthleteID
        
                                          LEFT JOIN
                                              (select
                                                  cat.AthleteID
                                              ,	max(cat.IWF_Calcul)		as "MaxIWF"
                                              ,	max(cat.PoidsTotal)		as "MaxTotal"
                                              FROM COMPET_ATHLETE as cat
                                              LEFT JOIN COMPET as cmp
                                                  on cmp.NomCompetition = cat.CATNomCompetition
                                              LEFT JOIN
                                                  (	SELECT DISTINCT
                                                          cmp.SaisonAnnee
                                                      FROM COMPET cmp
                                                      where cmp.SaisonAnnee = strftime('%Y', date('now', '+4 months'))
                                                      OR	  cmp.SaisonAnnee = strftime('%Y', date('now', '-8 months'))
                                                  ) as cms
                                                  on cms.SaisonAnnee = cmp.SaisonAnnee
                                               where cms.SaisonAnnee is not null
                                               group by cat.AthleteID
                                              ) as mxa
                                              on mxa.AthleteID = ath.AthleteID
        
                                          where  cla.row_num = 1
                                          )
                                          as atl
                                              on 1=1
                                      where cla.row_num = 1
                                      and mxa.Sexe = atl.Sexe
                                      and ath.nom <> atl.Nom
                                      ) as rng
                                  )
                              where rang<=10
                              """)


        # TEMPORARY
        #cur.execute("DROP TABLE IF EXISTS ATHLETES_SIMILAIRES")




        # Export data into CSV file
        cursor = conn.cursor()
        cursor.execute("""select distinct * FROM ATHLETE as ath 
              LEFT JOIN COMPET_ATHLETE as cat on cat.AthleteID= ath.AthleteID 
              LEFT JOIN COMPET as cmp on cmp.NomCompetition = cat.CATNomCompetition 
              LEFT JOIN CLUB as clb on clb.Club = cat.CATClub
              LEFT JOIN ATHLETE_PR as apr on apr.AthleteID = ath.AthleteID and apr.SaisonAnnee = cmp.SaisonAnnee""")
        with open("full_haltero_db.csv", "w") as csv_file:
            csv_writer = csv.writer(csv_file, delimiter=",")
            csv_writer.writerow([i[0] for i in cursor.description])
            csv_writer.writerows(cursor)

        dirpath = os.getcwd() + "/full_haltero_db.csv"
        print
        "Data exported Successfully into {}".format(dirpath)


        #cleaning des tables temporaires
        cur.execute("DROP TABLE IF EXISTS haltero_data_full")
        cur.execute("DROP TABLE IF EXISTS info_clubs")
        cur.execute("DROP TABLE IF EXISTS hf")
        cur.execute("DROP TABLE IF EXISTS df_old")
        cur.execute("DROP TABLE IF EXISTS df_ic_alias")
        cur.execute("DROP TABLE IF EXISTS df_ic_ffhm")
        cur.execute("DROP TABLE IF EXISTS df_ic_manual")
        cur.execute("DROP TABLE IF EXISTS df_min_int")
        cur.execute("DROP TABLE IF EXISTS minima_int")

        for res in cur.execute("""SELECT * FROM REPORT_EDF WHERE Perf is not null"""):
            print(res)

       # for res in cur.execute("""SELECT * FROM ATHLETES_SIMILAIRES"""):
        #    print(res)

        output_dir = Path(__file__).parent / "python" / "pages" / "parquet_tables"
        output_dir.mkdir(exist_ok=True)

        tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table';",conn)["name"]

        for table in tables:
            df = pd.read_sql(f"SELECT * FROM {table}", conn)
            df.to_parquet(output_dir / f"{table}.parquet", index=False)

    finally:
        # closing database connection.
        if conn:
            cur.close()
            conn.close()


main_code()
