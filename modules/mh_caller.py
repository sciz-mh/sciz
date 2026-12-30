#! /usr/bin/env python3

# IMPORTS
from classes.capa_meta import MetaCapa
from classes.being_troll import Troll
from classes.being_troll_private import TrollPrivate
from classes.being_troll_private_capa import TrollPrivateCapa
from classes.being import Being, rang_nom
from classes.being_mob import Mob
from classes.being_mob_meta import MetaMob
from classes.being_mob_private import MobPrivate
from classes.tresor_meta import MetaTresor
from classes.lieu import Lieu
from classes.guilde import Guilde
from classes.tresor import Tresor
from classes.tresor_private import TresorPrivate
from classes.champi import Champi
from classes.champi_private import ChampiPrivate
from classes.user_mh_call import MhCall
from sqlalchemy.dialects.postgresql import insert
import requests, datetime, json, re, time, html
import modules.globals as sg


def changes(maj, en_base):
    """Les lignes de maj ({'id': …, colonne: valeur}) dont une valeur diffère de en_base ({id en texte : ligne})"""
    return [d for d in maj if any(str(v) != str(en_base.get(str(d['id']), {}).get(k)) for k, v in d.items())]


def sans_deguisement(d, connu):
    """La mise à jour d'un monstre, sans son nom si celui que l'on connaît est meilleur (voir rang_nom)"""
    if not connu or 'nom' not in d or rang_nom(d['nom']) >= rang_nom(connu['nom']):
        return d
    return {k: v for k, v in d.items() if k not in ('nom', 'age', 'tag')}


# CLASS DEFINITION
class MhCaller:

    # Constructor
    def __init__(self):
        self.load_conf()

    # Configuration loader
    def load_conf(self):
        self.spURL = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_URL]
        self.spParamID = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_ID]
        self.spParamAPIKEY = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_APIKEY]
        self.spProfil4 = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_PROFIL4]
        self.spVue2 = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_VUE2]
        self.spParamTresors = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_VUE2_TRESORS]
        self.spParamChampis = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_VUE2_CHAMPIS]
        self.spParamLieux = sg.conf[sg.CONF_MH_SECTION][sg.CONF_SP_VUE2_LIEUX]
        self.ftpURL = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_URL]
        self.ftpTrolls2 = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_TROLLS2]
        self.ftpMonstres = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_MONSTRES]
        self.ftpTresors = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_TRESORS]
        self.ftpSorts = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_SORTS]
        self.ftpComps = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_COMPS]
        self.ftpGuildes = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_GUILDES]
        self.ftpEvents = sg.conf[sg.CONF_MH_SECTION][sg.CONF_FTP_EVENTS]
        self.ftpMaisonnees = sg.conf[sg.CONF_MH_SECTION].get(sg.CONF_FTP_MAISONNEES, 'Public_Maisonnees.json')
        self.ftpStations = sg.conf[sg.CONF_MH_SECTION].get(sg.CONF_FTP_STATIONS, 'Public_StationsTGV.txt')
        self.maisonnees, self.maisonnees_at = {}, None

    # Main MH caller (should never be a show-stopper, if MH is down for example)
    def call(self, user, scripts, verbose=False, manual=False):
        if scripts is None:
            scripts = ['profil4', 'vue2']
        res = True
        for script in scripts:
            try:
                mh_callable = getattr(self, script + '_sp_call')
                res &= mh_callable(user, verbose, manual)
            except Exception as e:
                sg.logger.warning('Error while calling script %s: %s' % (script, e))
                sg.logger.exception(e)
                sg.db.session.rollback()
        return res

    # Fichier public MH : UTF-8 avec BOM, puis décode les entités HTML (&#337;)
    def ftp_lines(self, path):
        mh_r = requests.get('https://%s/%s' % (self.ftpURL, path))
        return html.unescape(sg.texte_mh(mh_r)).split('\n')

    # Caller to MH Trolls2 FTP
    # See https://ftp.mountyhall.com/help.txt
    def trolls2_ftp_call(self):
        sg.logger.info('Calling trolls2 MH FTP...')
        # known guildes in SCIZ (there are inconsistance in MH : Trolls in guilde that do not exists)
        existing_guilde = [str(r.id) for r in sg.db.session.query(Guilde.id)]
        # Get the file
        sep = ';'
        lines = self.ftp_lines(self.ftpTrolls2)
        trolls = []
        i = 0
        for line in lines:
            if line.count(sep) >= 14: # Some lines are wrongly formated
                # Get the data for each troll
                # because of ";" in name, we have to do it the hard way :(
                troll = Troll()
                t = line.split(';');
                l = len(t)
                troll.blason_uri = t[l-1]
                if troll.blason_uri.startswith('base64') and l > 15:
                    # special URL data:image/jpg;base64,...
                    troll.blason_uri = ';'.join(t[l-2:l])
                    l = l-1
                troll.id = t[0]
                troll.nom = html.unescape(';'.join(t[1:l-13]))   # le fichier public écrit les accents rares en entités (« &#337; »)
                troll.race = t[l-13]
                troll.niv = t[l-12]
                troll.nb_kill = t[l-11]
                troll.nb_mort = t[l-10]
                troll.nb_mouche = t[l-9]
                troll.guilde_id = t[l-8]
                troll.guilde_rang = t[l-7]
                troll.etat = t[l-6]
                troll.intangible = t[l-5]
                troll.pnj = t[l-4]
                troll.ami_mh = t[l-3]
                troll.inscription_date = t[l-2]
                # Fix the data
                if not troll.inscription_date:
                    troll.inscription_date = None
                if (troll.guilde_id == '0' or troll.guilde_id == '1'):
                    troll.guilde_id = None
                elif not troll.guilde_id in existing_guilde:
                    troll.guilde_id = None
                troll.etat = None
                troll.intangible = troll.intangible != '0'
                troll.ami_mh = troll.ami_mh != '0'
                troll.pnj = troll.pnj != '0'
                if troll.blason_uri == 'https://www.mountyhall.com/images/Blasons/Blason_PJ/' + troll.id:
                    troll.blason_uri = 'https://blason.mountyhall.com/Blason_PJ/' + troll.id
                trolls.append(troll)
                i += 1
                if i % 100 == 0:
                    time.sleep(0.1)
        # insert being
        existing = [str(r.id) for r in sg.db.session.query(Being.id).filter(Being.id.in_([troll.id for troll in trolls])).all()]
        to_insert = [troll for troll in trolls if str(troll.id) not in existing]
        if len(to_insert) > 0:
            with sg.db.engine.begin() as conn2:
                conn2.execute(Being.__table__.insert(), [sg.row2dict(Being(id=troll.id, nom=troll.nom, type='Trõll')) for troll in to_insert])
        # insert troll (as of june 2025, there are troll present in being but not in being_troll, so we have to build another to_insert)
        existing = [str(r.id) for r in sg.db.session.query(Troll.id).filter(Troll.id.in_([troll.id for troll in trolls])).all()]
        to_insert = [troll for troll in trolls if str(troll.id) not in existing]
        to_update = [troll for troll in trolls if str(troll.id) in existing]
        # Bulk insert new objects
        if len(to_insert) > 0:
            with sg.db.engine.begin() as conn2:
                conn2.execute(Troll.__table__.insert(), [sg.row2dict(troll) for troll in to_insert])
        # Bulk update old objects
        if len(to_update) > 0:
            session = sg.db.new_session()
            session.bulk_update_mappings(Troll, [sg.row2dictWithoutNone(troll) for troll in to_update])
            session.commit()
            session.close()

    # Caller to the MH Monstres FTP
    # See https://ftp.mountyhall.com/help.txt
    def monstres_ftp_call(self):
        sg.logger.info('Calling monstres MH FTP...')
        # Get the file
        sep = ';'
        lines = self.ftp_lines(self.ftpMonstres)
        session = sg.db.new_session()
        for line in lines:
            if line.count(sep) > 0:
                # Get the data for each mob_meta
                metamob = MetaMob()
                metamob.id, metamob.nom, metamob.determinant, metamob.blason_uri = line.split(sep)
                # Upsert the troll
                sg.db.upsert(metamob, session)
        # Some data are missing...
        missing_mobs = [
            {'id': -1, 'nom': 'Diablotin', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/Diablotin.jpg'},
            {'id': -2, 'nom': 'Pseudo-Dragon', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/OF_PseudoDragon.jpg'},
            {'id': -3, 'nom': 'Zombi', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/Zombi.jpg'},
            {'id': -4, 'nom': 'Essaim Cratérien', 'determinant': 'un', 'blason_uri': '-'},
            {'id': -5, 'nom': 'Gowap', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/BO_Gowap.jpg'},
            {'id': -6, 'nom': 'Ver Carnivore', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/GO_Vcg.jpg'},
            {'id': -7, 'nom': 'Familier', 'determinant': 'un', 'blason_uri': '-'},
            {'id': -8, 'nom': 'Gnu', 'determinant': 'un', 'blason_uri': 'https://www.mountyhall.com/images/Monstres/GnuSauvage.jpg'}
        ]
        for missing_mob in missing_mobs:
            metamob = MetaMob()
            for key in missing_mob:
                setattr(metamob, key, missing_mob[key])
            sg.db.upsert(metamob, session)
        session.commit()
        session.close()

    # Caller to the MH Tresors FTP
    # See https://ftp.mountyhall.com/help.txt
    def tresors_ftp_call(self):
        sg.logger.info('Calling tresors MH FTP...')
        # Get the file
        sep = ';'
        lines = self.ftp_lines(self.ftpTresors)
        session = sg.db.new_session()
        for line in lines:
            if line.count(sep) > 0:
                # Get the data for each tresor_meta
                metatresor = MetaTresor()
                metatresor.id, metatresor.nom, metatresor.type = line.split(sep)
                # Fix the data
                metatresor.nom = re.sub(r'\s*:\s*$', '', metatresor.nom)
                # Upsert the troll
                sg.db.upsert(metatresor, session)
        session.commit()

    # Caller to the MH Sorts/Competences FTP
    # See https://ftp.mountyhall.com/help.txt
    def capas_ftp_call(self):
        # Fetch MH Sorts from FTP
        sg.logger.info('Calling Sorts MH FTP...')
        sep = ';'
        lines = self.ftp_lines(self.ftpSorts)
        session = sg.db.new_session()
        for line in lines:
            if line.find(sep) > 0:
                meta_id, meta_nom, meta_subtype, meta_pa, meta_duree, meta_rm, meta_surface, meta_zone = line.split(sep)
                metacapa = MetaCapa(id=meta_id, nom=meta_nom, type='Sortilège', subtype=meta_subtype, pa=meta_pa)
                sg.db.upsert(metacapa, session)
        session.commit()
        session.close()
        # Fetch MH Comps (Metacapas) from FTP
        sg.logger.info('Calling Comps MH FTP...')
        sep = ';'
        lines = self.ftp_lines(self.ftpComps)
        session = sg.db.new_session()
        for line in lines:
            if line.find(sep) > 0:
                meta_id, meta_nom, meta_subtype, meta_pa, meta_pourcentage_base, meta_niv_min = line.split(sep)
                metacapa = MetaCapa(id='-' + meta_id, nom=meta_nom, type='Compétence', subtype=meta_subtype, pa=meta_pa)
                sg.db.upsert(metacapa, session)
        # Some data are missing...
        # as of June 2025, not missing, id 1, 2, 3, 4,15 for reserved sort . I cleanup the database for the doubles
        session.commit()
        session.close()

    def get_with_retries(self, user, url):
        for iRetry in range(6):
            try:
                return requests.get(url)
            except Exception as e:
                if hasattr(e, 'message'):
                    msg = e.message
                else:
                    msg = e.__class__.__name__
                sg.logger.warning("Error %s in GET for %s, try %s" % (msg, user.id, iRetry))
                time.sleep(pow(2, iRetry) * 0.1)
        sg.logger.warning("Give up GET for %s" % (user.id))
        return None

    # Trace l'appel d'un SP dynamique ; en cas d'erreur MH, l'enregistre (trõll désactivé : un appel par jour jusqu'à
    # son retour ; trõll inexistant ou mauvais mot de passe : plus d'appel) et renvoie None, sinon renvoie l'appel à enregistrer
    def sp_error(self, user, mh_r, label, now, manual, verbose, verbose_msg):
        log_label = 'profil4' if label == 'Profil4' else label
        mh_call = MhCall(user_id=user.id, nom=label, type='Dynamique', time=now, status=0, manual=manual)
        if mh_r.status_code != 200:
            sg.logger.warning('Could not request %s for user %s, got HTTP code %d' % (log_label, user.id, mh_r.status_code,))
            mh_call.status = 4
            sg.db.upsert(mh_call)
            return None
        res = re.search(r'Erreur\s+(\d)', sg.texte_mh(mh_r))
        if res is None:
            if user.mh_sp_avant_desactivation is not None:
                sg.logger.info('User %s is back, restoring SP limits' % user.id)
                user.mh_actif()
                sg.db.upsert(user)
            return mh_call
        mh_call.status = res.group(1)
        sg.db.upsert(mh_call)
        msgStatus = '3 (bad password)' if mh_call.status == '3' else mh_call.status
        sg.logger.warning('Error %s while calling %s for user %s' % (msgStatus, log_label, user.id))
        if mh_call.status in ('6', '2', '3'):
            if mh_call.status == '6':
                user.mh_desactive()
            else:
                user.max_mh_sp_dynamic, user.mh_sp_avant_desactivation = 0, None
            if mh_call.status != '3':
                for p in user.partages:
                    p.disablePropagation()
                    sg.db.upsert(p)
            sg.db.upsert(user)
        if verbose:
            print(verbose_msg % user.id)
        return None

    # Caller to the Profil4 SP
    def profil4_sp_call(self, user, verbose=False, manual=False):
        sg.logger.info('Calling profil4 for user %s' % user.id)
        now = datetime.datetime.now()
        # Fetch the data from MH
        mh_r = self.get_with_retries(user, 'https://%s/%s?%s=%s&%s=%s' % (self.spURL, self.spProfil4, self.spParamID, user.id, self.spParamAPIKEY, user.mh_api_key))
        if mh_r is None:
            return False
        mh_call = self.sp_error(user, mh_r, 'Profil4', now, manual, verbose, 'Erreur lors de la mise à jour du troll n°%s')
        if mh_call is None:
            return False
        # Parse the data
        sg.db.upsert(mh_call)
        data = json.loads(sg.texte_mh(mh_r))
        # Troll
        troll = Troll()
        troll.id = data['troll']['id']
        troll.nom = html.unescape(str(data['troll']['nom']))   # MountyHall envoie un nom fait de chiffres (« 100 ») comme un nombre
        troll.niv = data['troll']['niveau']
        troll.race = data['troll']['race']
        troll.guilde_id = data['troll']['guilde']
        # guilde is now an array, keep only the first one
        if (hasattr(troll.guilde_id, '__len__')):
            if troll.guilde_id:
                troll.guilde_id = troll.guilde_id[0]
            else:
                troll.guilde_id = None
        sg.db.upsert(troll)
        # TrollPrivate
        troll_private = TrollPrivate()
        troll_private.troll_id = troll_private.viewer_id = data['troll']['id']
        troll_private.pi = data['troll']['piTotaux']
        troll_private.pi_disp = data['troll']['piDispo']
        troll_private.pos_x = data['situation']['x']
        troll_private.pos_y = data['situation']['y']
        troll_private.pos_n = data['situation']['n']
        # data['situation']['ph'] ?
        troll_private.pa = data['situation']['pa']
        troll_private.next_dla = datetime.datetime.fromtimestamp(data['situation']['dla']).strftime('%Y-%m-%d %H:%M:%S')
        troll_private.malus_arm = data['situation']['nbTouche']
        troll_private.fatigue = data['situation']['fatigue']['CAR'] + data['situation']['fatigue']['BM']
        troll_private.camouflage = data['situation']['camouflage']
        troll_private.invisible = data['situation']['invisible']
        troll_private.intangible = data['situation']['intangible']
        troll_private.nb_parade_prog = data['situation']['nbParades']
        troll_private.nb_ctr_att_prog = data['situation']['nbCA']
        troll_private.nb_att_sub = data['situation']['nbEsq']
        troll_private.immobile = data['situation']['glue']
        troll_private.terre = data['situation']['aTerre']
        troll_private.course = data['situation']['course']
        troll_private.levite = data['situation']['levitation']
        troll_private.nb_retraite_prog = data['situation']['nbRetraites']
        troll_private.dir_retraite_prog = data['situation']['dirRetraites']
        troll_private.base_tour_min = troll_private.base_tour_max = data['situation']['dureeTour']
        # data['situation']['vueHMax'] ?
        troll_private.base_att_min = troll_private.base_att_max = data['caracs']['att']['CAR']
        troll_private.bonus_att_phy = data['caracs']['att']['BMP']
        troll_private.bonus_att_mag = data['caracs']['att']['BMM']
        troll_private.base_esq_min = troll_private.base_esq_max = data['caracs']['esq']['CAR']
        troll_private.bonus_esq_phy = data['caracs']['esq']['BMP']
        troll_private.bonus_esq_mag = data['caracs']['esq']['BMM']
        troll_private.base_deg_min = troll_private.base_deg_max = data['caracs']['deg']['CAR']
        troll_private.bonus_deg_phy = data['caracs']['deg']['BMP']
        troll_private.bonus_deg_mag = data['caracs']['deg']['BMM']
        troll_private.base_reg_min = troll_private.base_reg_max = data['caracs']['reg']['CAR']
        troll_private.bonus_reg_phy = data['caracs']['reg']['BMP']
        troll_private.bonus_reg_mag = data['caracs']['reg']['BMM']
        troll_private.base_pdv_min = troll_private.base_pdv_max = data['caracs']['pvMax']['CAR']
        troll_private.bonus_pdv_phy = data['caracs']['pvMax']['BMP']
        troll_private.bonus_pdv_mag = data['caracs']['pvMax']['BMM']
        troll_private.pdv = data['caracs']['pvActuels']['CAR']
        # data['caracs']['pvActuels']['BMP']
        # data['caracs']['pvActuels']['BMM']
        troll_private.base_vue_min = troll_private.base_vue_max = data['caracs']['vue']['CAR']
        troll_private.bonus_vue_phy = data['caracs']['vue']['BMP']
        troll_private.bonus_vue_mag = data['caracs']['vue']['BMM']
        troll_private.base_rm_min = troll_private.base_rm_max = data['caracs']['rm']['CAR']
        troll_private.bonus_rm_phy = data['caracs']['rm']['BMP']
        troll_private.bonus_rm_mag = data['caracs']['rm']['BMM']
        troll_private.base_mm_min = troll_private.base_mm_max = data['caracs']['mm']['CAR']
        troll_private.bonus_mm_phy = data['caracs']['mm']['BMP']
        troll_private.bonus_mm_mag = data['caracs']['mm']['BMM']
        troll_private.base_arm_min = troll_private.base_arm_max = data['caracs']['arm']['CAR']
        troll_private.bonus_arm_phy = data['caracs']['arm']['BMP']
        troll_private.bonus_arm_mag = data['caracs']['arm']['BMM']
        troll_private.base_tour_min = troll_private.base_tour_max = data['caracs']['dla']['CAR']
        troll_private.bonus_tour_phy = data['caracs']['dla']['BMP']
        troll_private.bonus_tour_mag = data['caracs']['dla']['BMM']
        # data['caracs']['poids']['CAR']
        troll_private.malus_poids_phy = data['caracs']['poids']['BMP']
        troll_private.malus_poids_mag = data['caracs']['poids']['BMM']
        troll_private.base_concentration = data['caracs']['concentration']['CAR']
        troll_private.bonus_concentration_phy = data['caracs']['concentration']['BMP']
        troll_private.bonus_concentration_mag = data['caracs']['concentration']['BMM']
        troll_private.last_sp4_update_at = now
        troll_private.last_sp4_update_by = user.id
        troll_private.last_seen_at = now
        troll_private.last_seen_by = user.id
        troll_private.last_seen_with = 'SP4'
        sg.db.upsert(troll_private)
        # Compétences et sorts : 2 requêtes (référentiel et capacités actuelles) au lieu d'une par niveau
        session = sg.db.new_session()
        capas = data['competences'] + data['sorts']
        metacapas = {m.nom: m for m in session.query(MetaCapa).filter(MetaCapa.nom.in_([c['nom'] for c in capas]))}
        current = {(c.metacapa_id, c.niv): c for c in session.query(TrollPrivateCapa).filter(TrollPrivateCapa.troll_id == user.id,
                                                                                         TrollPrivateCapa.viewer_id == user.id)}
        kept, keep_all = set(), set()  # (metacapa, niveau) donnés par le SP4 ; capacités à ne pas toucher (erreur)
        for capa in capas:
            metacapa = metacapas.get(capa['nom'])
            if metacapa is None:
                sg.logger.warning("unknown capa '%s' retrieved from MH while updating troll %s" % (capa['nom'], user.id))
                continue
            try:
                keep_all.add(metacapa.id)  # retiré plus bas si tout s'est bien passé
                sub = list(capa['types'])[0] if capa.get('types') else None
                for n, percent in enumerate(capa['niveaux'], 1):
                    troll_private_capa = current.get((metacapa.id, n)) or TrollPrivateCapa()
                    troll_private_capa.troll_id = user.id
                    troll_private_capa.viewer_id = user.id
                    troll_private_capa.metacapa_id = metacapa.id
                    troll_private_capa.niv = n
                    troll_private_capa.percent = percent
                    troll_private_capa.subtype = sub
                    troll_private_capa.bonus = capa['bonus']
                    kept.add((metacapa.id, n))
                    sg.db.upsert(troll_private_capa, session)
                keep_all.discard(metacapa.id)
            except Exception as e:
                sg.logger.warning("Error capa '%s' retrieved from MH while updating troll %s" % (capa['nom'], user.id))
                sg.logger.exception(e)
        # Capacités (ou niveaux) que le SP4 ne donne plus : le trõll ne les a plus (oubliées, désapprises)
        if kept:
            for (metacapa_id, niv), old_capa in current.items():
                if (metacapa_id, niv) not in kept and metacapa_id not in keep_all:
                    sg.logger.info('capa %s niv %s no longer known by troll %s, removing' % (metacapa_id, niv, user.id))
                    session.delete(old_capa)
        session.commit()
        session.close()
        if verbose:
            print('Troll n°%s mis à jour' % user.id)
        return True

    # Caller to the Vue2 SP
    def vue2_sp_call(self, user, verbose=False, manual=False):
        sg.logger.info('Calling vue2 for user %s' % user.id)
        now = datetime.datetime.now()
        # Fetch the data from MH
        mh_r = self.get_with_retries(user, 'https://%s/%s?%s=%s&%s=%s&%s=1&%s=1&%s=1' % (self.spURL, self.spVue2, self.spParamID, user.id, self.spParamAPIKEY, user.mh_api_key, self.spParamLieux, self.spParamTresors, self.spParamChampis))
        if mh_r is None:
            return False
        mh_call = self.sp_error(user, mh_r, 'Vue2', now, manual, verbose, 'Erreur lors de la mise à jour de la vue du troll n°%s')
        if mh_call is None:
            return False
        sg.db.upsert(mh_call)
        # Parse the data
        lines = html.unescape(sg.texte_mh(mh_r)).split('\n')  # MH encode certains caractères en entités HTML (&#337;)
        self.store_vue(user.id, lines, now, 'SV2')
        if verbose:
            print('Vue du troll n°%s mis à jour' % user.id)
        return True

    # Enregistre une vue au format du SP Vue2 (aussi utilisé pour le mail de Vision lointaine) ; les coteries la lisent par leurs membres
    @staticmethod
    def store_vue(viewer_id, lines, now, seen_with):
        sep = ';'
        flag = 0 # 1 is Troll, 2 is Mob, 3 is Orig, 4 is Lieux
        objs_set = None
        for line in lines:
            # BULK INSERT/UPDATE
            if line.startswith('#') and objs_set is not None:
                for cls in objs_set:
                    # Une vue reçue en retard (mail) ne remplace pas une position vue depuis
                    key = {TrollPrivate: 'troll_id', MobPrivate: 'mob_id', TresorPrivate: 'tresor_id', ChampiPrivate: 'champi_id', Lieu: 'id'}.get(cls)
                    if key is not None:
                        recent = sg.db.session.query(getattr(cls, key)).filter(getattr(cls, key).in_([getattr(obj, key) for obj in objs_set[cls]]), cls.last_seen_at > now)
                        if cls is not Lieu: recent = recent.filter(cls.viewer_id == viewer_id)
                        recent = {str(r[0]) for r in recent}
                        objs_set[cls] = [obj for obj in objs_set[cls] if str(getattr(obj, key)) not in recent]
                    # Separate existing and new objects
                    if cls in [Mob, Troll, Tresor, Champi, Lieu]: # Not a private
                        existing = [str(r.id) for r in sg.db.session.query(cls.id).filter(cls.id.in_([obj.id for obj in objs_set[cls]])).all()]
                        to_insert = [obj for obj in objs_set[cls] if obj.id not in existing]
                        to_update = [obj for obj in objs_set[cls] if obj.id in existing]
                    else:
                        attr_id = 'owner_id'
                        if cls is TrollPrivate: attr_id = 'troll_id'
                        if cls is MobPrivate: attr_id = 'mob_id'
                        if cls is TresorPrivate: attr_id = 'tresor_id'
                        if cls is ChampiPrivate: attr_id = 'champi_id'
                        existing = [str(getattr(r, attr_id)) for r in sg.db.session.query(getattr(cls, attr_id)).filter(getattr(cls, attr_id).in_([getattr(obj, attr_id) for obj in objs_set[cls]]), cls.viewer_id == viewer_id).all()]
                        to_insert = [obj for obj in objs_set[cls] if str(getattr(obj, attr_id)) not in existing]
                        to_update = [obj for obj in objs_set[cls] if str(getattr(obj, attr_id)) in existing]
                    # Bulk insert new objects
                    if len(to_insert) > 0:
                        if cls is Troll:
                            with sg.db.engine.begin() as conn2:
                                conn2.execute(insert(Being.__table__).on_conflict_do_nothing(), [sg.row2dict(Being(id=obj.id, type='Trõll')) for obj in to_insert])
                        if cls is Mob:
                            for obj in to_insert: obj.mort = False
                            with sg.db.engine.begin() as conn2:
                                conn2.execute(insert(Being.__table__).on_conflict_do_nothing(), [sg.row2dict(Being(id=obj.id, nom=obj.nom, type='Monstre')) for obj in to_insert])
                        with sg.db.engine.begin() as conn2:
                            conn2.execute(insert(cls.__table__).on_conflict_do_nothing(), [sg.row2dict(obj) for obj in to_insert])
                    # Bulk update old objects
                    maj = [sg.row2dictWithoutNone(obj) for obj in to_update]
                    if cls in (Mob, Tresor) and maj:   # presque toujours déjà à jour : ne réécrit que ce qui change
                        cols = sorted({k for d in maj for k in d})
                        rows = sg.db.session.query(*(getattr(cls, k) for k in cols)).filter(cls.id.in_([d['id'] for d in maj]))
                        connus = {str(r.id): r._asdict() for r in rows}
                        if cls is Mob: maj = [sans_deguisement(d, connus.get(str(d['id']))) for d in maj]
                        maj = changes(maj, connus)
                    if maj:
                        session = sg.db.new_session()
                        session.bulk_update_mappings(cls, maj)
                        session.commit()
                        session.close()
                objs_set = None
            # PARSING
            if line.upper() == '#DEBUT TROLLS':
                flag, objs_set = 1, {Troll: [], TrollPrivate: []}
            elif line.upper() == '#DEBUT MONSTRES':
                flag, objs_set = 2, {Mob: [], MobPrivate: []}
            elif line.upper() == '#DEBUT ORIGINE':
                flag, objs_set = 3, {TrollPrivate: []}
            elif line.upper() == '#DEBUT LIEUX':
                flag, objs_set = 4, {Lieu: []}
            elif line.upper() == '#DEBUT TRESORS':
                flag, objs_set = 5, {Tresor: [], TresorPrivate: []}
            elif line.upper() == '#DEBUT CHAMPIGNONS':
                flag, objs_set = 6, {Champi: [], ChampiPrivate: []}
            elif not line.startswith('#') and line is not None and line != '':
                if flag == 1:
                    troll_id, troll_pos_x, troll_pos_y, troll_pos_n = line.split(sep)
                    troll = Troll(id=troll_id)
                    troll_private = TrollPrivate(troll_id=troll_id, viewer_id=viewer_id,
                                                 pos_x=troll_pos_x, pos_y=troll_pos_y, pos_n=troll_pos_n,
                                                 last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)

                    objs_set[Troll].append(troll)
                    objs_set[TrollPrivate].append(troll_private)
                elif flag == 2:
                    # manage ";" inside the name : get fist part (id), last part (count) and all others together for the name
                    t = line.split(sep)
                    l = len(t)
                    mob_id = t[0]
                    # avoid conflict between Abishai Rose and troll Jàïmérÿ
                    if mob_id != '1':
                        mob_pos_x = t[l-3]
                        mob_pos_y = t[l-2]
                        mob_pos_n = t[l-1]
                        mob_nom = html.unescape(';'.join(t[1:l-3]))
                        mob = Mob(id=mob_id, mort=False if seen_with == 'SV2' else None)   # un mail en retard ne ressuscite pas un monstre
                        mob.nom, mob.age, mob.tag = Being.parse_name(mob_id, mob_nom)
                        mob_private = MobPrivate(mob_id=mob_id, viewer_id=viewer_id,
                                                 pos_x=mob_pos_x, pos_y=mob_pos_y, pos_n=mob_pos_n,
                                                 last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)
                        objs_set[Mob].append(mob)
                        objs_set[MobPrivate].append(mob_private)
                elif flag == 3:
                    obj, troll_pos_x, troll_pos_y, troll_pos_n = line.split(sep)
                    troll_private = TrollPrivate(troll_id=viewer_id, viewer_id=viewer_id,
                                                 pos_x=troll_pos_x, pos_y=troll_pos_y, pos_n=troll_pos_n,
                                                 last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)
                    objs_set[TrollPrivate].append(troll_private)
                elif flag == 4:
                    t = line.split(sep)
                    l = len(t)
                    lieu_id = t[0]
                    lieu_pos_x = t[l-3]
                    lieu_pos_y = t[l-2]
                    lieu_pos_n = t[l-1]
                    lieu_nom = html.unescape(';'.join(t[1:l-3]))
                    lieu = Lieu(id=lieu_id, nom=lieu_nom,
                                pos_x=lieu_pos_x, pos_y=lieu_pos_y, pos_n=lieu_pos_n,
                                last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)
                    if 'Portail' in lieu_nom:
                        lieu.type = 'Portail'
                    if 'Piège' in lieu_nom:
                        lieu.type = 'Piège'
                    objs_set[Lieu].append(lieu)
                elif flag == 5:
                    tresor_id, tresor_type, tresor_pos_x, tresor_pos_y, tresor_pos_n = line.split(sep)
                    tresor = Tresor(id=tresor_id, type=tresor_type)
                    tresor_private = TresorPrivate(tresor_id=tresor_id, viewer_id=viewer_id,
                                                   pos_x=tresor_pos_x, pos_y=tresor_pos_y, pos_n=tresor_pos_n,
                                                   last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)
                    objs_set[Tresor].append(tresor)
                    objs_set[TresorPrivate].append(tresor_private)
                elif flag == 6:
                    champi_id, obj, champi_pos_x, champi_pos_y, champi_pos_n = line.split(sep)
                    champi = Champi(id=champi_id)
                    champi_private = ChampiPrivate(champi_id=champi_id, viewer_id=viewer_id,
                                                   pos_x=champi_pos_x, pos_y=champi_pos_y, pos_n=champi_pos_n,
                                                   last_seen_at=now, last_seen_by=viewer_id, last_seen_with=seen_with)
                    objs_set[Champi].append(champi)
                    objs_set[ChampiPrivate].append(champi_private)

    # Caller to MH Events FTP
    # See https://ftp.mountyhall.com/evenements/
    def events_ftp_call(self):
        sg.logger.info('Calling Morts MH FTP...')
        # Get the file
        sep = ';'
        yesterday = datetime.date.today() - datetime.timedelta(days=1)
        lines = self.ftp_lines(self.ftpEvents.replace('yyyymmdd', yesterday.strftime("%Y%m%d")).replace('yyyy', yesterday.strftime("%Y")))
        mobs = []
        for line in lines:
            if line.count(sep) == 6: # Some lines are wrongly formated
                # Get the data
                time, att_id, att_nom, def_id, def_nom, type, desc = line.split(sep)
                mob = Mob(mort=True)
                mob.id = def_id if (len(def_id) >= 7) else (att_id if (len(att_id) >= 7 and def_id == "0") else None)
                if mob.id is not None and type == "MORT":
                    mobs.append(mob)
        # Separate existing and new objects
        existing = [str(r.id) for r in sg.db.session.query(Mob.id).filter(Mob.id.in_([mob.id for mob in mobs])).all()]
        to_update = [mob for mob in mobs if str(mob.id) in existing]
        # Bulk update old objects
        if len(to_update) > 0:
            session = sg.db.new_session()
            session.bulk_update_mappings(Mob, [sg.row2dictWithoutNone(mob) for mob in to_update])
            session.commit()
            session.close()

    # Gares de T.G.V. (liste publique MH) : marque les lieux connus, ajoute les autres
    def stations_ftp_call(self):
        sg.logger.info('Calling Stations TGV MH FTP...')
        # id;x;y;n;prix;facteur;nom
        gares = [re.fullmatch(r'(\d+);(-?\d+);(-?\d+);(-?\d+);(\d+);(\d+(?:\.\d+)?);(.*)', line.strip().lstrip('\ufeff')) for line in self.ftp_lines(self.ftpStations)]
        gares = [dict(zip(('id', 'pos_x', 'pos_y', 'pos_n', 'tgv_prix'), map(int, m.groups()[:5])), tgv_facteur=float(m[6]), nom=(m[7].strip() or 'Station')[:250], type='Lieu', tgv=True, destroyed=False) for m in gares if m]
        gares = list({g['id']: g for g in gares}.values())   # la liste répète parfois une gare
        if not gares:   # page d'erreur ou fichier vide : on garde les gares connues
            sg.logger.warning('Liste des stations TGV vide ou illisible')
            return
        with sg.db.sessionMaker() as session:
            session.query(Lieu).filter(Lieu.tgv.is_(True), Lieu.id.notin_([g['id'] for g in gares])).update({'tgv': False, 'tgv_prix': None, 'tgv_facteur': None}, synchronize_session=False)
            ajout = insert(Lieu.__table__).values(gares)
            # Le nom et le type d'un lieu déjà connu restent ceux des vues, plus précis
            session.execute(ajout.on_conflict_do_update(index_elements=['id'], set_={c: ajout.excluded[c] for c in ('pos_x', 'pos_y', 'pos_n', 'tgv', 'tgv_prix', 'tgv_facteur', 'destroyed')}))
            session.commit()

    # Maisonnées officielles (liste publique MH, refaite chaque nuit) : relue une fois par jour, ou après 10 minutes si elle a manqué
    def maisonnee_officielle(self, troll_id):
        """Numéros des trõlls de la même maisonnée, d'après MountyHall ; liste vide si le trõll n'y figure pas"""
        now = datetime.datetime.now()
        if self.maisonnees_at is None or now >= self.maisonnees_at:
            try:
                mh_r = requests.get('https://%s/%s' % (self.ftpURL, self.ftpMaisonnees), timeout=30)
                mh_r.raise_for_status()
                familles = [[int(t) for t in m['Trolls']] for m in json.loads(mh_r.content.decode('utf-8-sig'))]
                self.maisonnees, self.maisonnees_at = {t: f for f in familles for t in f}, now + datetime.timedelta(days=1)
            except Exception as e:
                sg.logger.warning('Liste des maisonnées MH illisible : %s' % e)
                self.maisonnees_at = now + datetime.timedelta(minutes=10)
        return self.maisonnees.get(int(troll_id), [])

    # Caller to MH Guildes FTP
    # See https://ftp.mountyhall.com/help.txt
    def guildes_ftp_call(self):
        sg.logger.info('Calling Guildes MH FTP...')
        # Get the file
        sep = ';'
        lines = self.ftp_lines(self.ftpGuildes)
        guildes = []
        for line in lines:
            if line.count(sep) >= 2: # Some lines are wrongly formated
                # manage ";" inside the name : get fist part (id), last part (count) and all others together for the name
                t = line.split(';')
                guilde_id = t[0]
                guilde_count = t[len(t)-1]
                guilde_nom = html.unescape(';'.join(t[1:len(t)-1]))
                guilde = Guilde(id=guilde_id, nom=guilde_nom, count=guilde_count)
                guildes.append(guilde)
        # Separate existing and new objects
        existing = [str(r.id) for r in sg.db.session.query(Guilde.id).filter(Guilde.id.in_([guilde.id for guilde in guildes])).all()]
        to_insert = [guilde for guilde in guildes if str(guilde.id) not in existing]
        to_update = [guilde for guilde in guildes if str(guilde.id) in existing]
        # Bulk insert new objects
        if len(to_insert) > 0:
            with sg.db.engine.begin() as conn2:
                conn2.execute(Guilde.__table__.insert(), [sg.row2dict(guilde) for guilde in to_insert])
        # Bulk update old objects
        if len(to_update) > 0:
            session = sg.db.new_session()
            session.bulk_update_mappings(Guilde, [sg.row2dictWithoutNone(guilde) for guilde in to_update])
            session.commit()
            session.close()


if __name__ == '__main__':   # python3 -m modules.mh_caller
    base = {'1': {'id': 1, 'age': 'Bébé', 'mort': False}, '2': {'id': 2, 'age': None, 'mort': True}}
    assert changes([{'id': '1', 'age': 'Bébé', 'mort': False}], base) == []
    assert [d['id'] for d in changes([{'id': '1', 'age': 'Jeune'}, {'id': '2', 'age': 'Bébé'}, {'id': '2', 'mort': False}, {'id': '3', 'age': 'Bébé'}], base)] == ['1', '2', '2', '3']
    assert [rang_nom(n) for n in (None, 'une Créature Floue', 'Gros Abishaii Rose', '**** un Poisson Rouge', 'un Démon Flou', 'Gnoll Flou', 'Mohrg')] == [-1, 0, 0, 0, 1, 2, 2]
    vu = {'id': '5', 'nom': 'Créature Floue', 'mort': False}
    assert sans_deguisement(vu, {'nom': 'Gnoll Flou'}) == {'id': '5', 'mort': False} and sans_deguisement(vu, {'nom': 'Poisson Rouge'}) == vu == sans_deguisement(vu, None)
    assert sans_deguisement({'id': '5', 'nom': 'Gnoll Flou', 'age': 'Ancien'}, {'nom': 'Poisson Rouge'})['nom'] == 'Gnoll Flou'
    print('mh_caller : ok')
