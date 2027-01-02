package com.shuyah.store

import android.animation.ObjectAnimator
import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Context
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageInstaller
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.fragment.app.FragmentActivity
import org.json.JSONObject

/**
 * APPLICATION ShuyahStore : affiche le site ShuyahStore COMPLET (catalogue, fiches, avis, compte…) dans une fenêtre intégrée, et lui donne
 * accès au téléphone par le pont `Pont` : installer, mettre à jour, désinstaller, savoir ce qui est installé, verrou par empreinte.
 *
 * Pour un développeur WinDev : c'est un champ « navigateur » plein écran. Le site reste TOUJOURS à jour (rien à réinstaller quand on le
 * modifie) ; l'application ajoute seulement ce qu'un site ne peut pas faire. Hors connexion : page « Pas de connexion » avec « Réessayer ».
 *
 * Règles : seules les pages de ShuyahStore (site et API) se chargent dans la fenêtre ; tout autre lien s'ouvre dans le navigateur du téléphone ;
 * le bouton Retour revient à la page précédente et ferme l'application à la première page.
 */
class WebActivity : FragmentActivity() {
    private companion object { const val DELAI_VERIFICATION = 180_000L }   // attente avant de proposer de rouvrir la fenêtre d'Android
    private lateinit var web: WebView
    private lateinit var progression: ProgressBar
    private var choixFichier: ValueCallback<Array<Uri>>? = null
    private val adresseSite: Uri = Uri.parse(BuildConfig.SITE_URL)
    private val adresseApi: Uri = Uri.parse(BuildConfig.API_URL)

    // Choix d'un fichier par le site (dépôt d'un APK, icône, « Vérifier un fichier »)
    private val selecteurFichier = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        choixFichier?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(r.resultCode, r.data)); choixFichier = null
    }

    // Autorisation de notifier (Android 13 et plus) : demandée une seule fois ; l'utilisateur peut la refuser sans perdre le reste de l'application
    private val demandeNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    // ---- ENREGISTREMENT D'ÉCRAN DE DÉBOGAGE : accord d'Android, puis démarrage du service d'enregistrement (voir EnregistreurEcran.kt)
    private val demandeEnregistrement = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val donnees = r.data
        if (r.resultCode == RESULT_OK && donnees != null) {
            val depart = Intent(this, ServiceEnregistrementEcran::class.java).setAction(ServiceEnregistrementEcran.ACTION_DEMARRER)
                .putExtra(ServiceEnregistrementEcran.EXTRA_CODE, r.resultCode).putExtra(ServiceEnregistrementEcran.EXTRA_DONNEES, donnees)
            startForegroundService(depart)
        } else Toast.makeText(this, "Enregistrement d'écran non autorisé", Toast.LENGTH_SHORT).show()
    }
    // Android 13 et plus : la notification « enregistrement en cours » doit être autorisée ; la suite est lancée quelle que soit la réponse
    private var suiteApresNotifications: (() -> Unit)? = null
    private val demandeNotificationsEnregistrement = registerForActivityResult(ActivityResultContracts.RequestPermission()) { suiteApresNotifications?.invoke(); suiteApresNotifications = null }
    private var clignotement: ObjectAnimator? = null

    /**
     * Icône DISCRÈTE de l'enregistrement d'écran (débogage) : un petit rond translucide en bas à gauche, au-dessus du site, donc présent aussi sur la page de
     * connexion. Toucher = commencer ; pendant l'enregistrement il devient rouge et clignote ; toucher = arrêter et envoyer la vidéo.
     */
    private fun installerIconeEnregistrement(zone: FrameLayout) {
        EnregistreurEcran.nettoyer(this)                                    // vieilles vidéos (plus de 7 jours) effacées
        val d = resources.displayMetrics.density
        val discret = Color.parseColor("#E60B1F3A")
        val icone = TextView(this).apply {
            text = "●"; textSize = 22f; gravity = Gravity.CENTER; setTextColor(Color.WHITE)
            contentDescription = "Enregistrer l'écran pour le débogage"
            background = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(discret) }
            alpha = 0.92f
            setOnClickListener { basculerEnregistrement() }
        }
        zone.addView(icone, FrameLayout.LayoutParams((46 * d).toInt(), (46 * d).toInt(), Gravity.BOTTOM or Gravity.START).apply { leftMargin = (10 * d).toInt(); bottomMargin = (96 * d).toInt() })
        EnregistreurEcran.auChangement = { actif, fichier ->
            // Aspect : rouge et clignotant pendant l'enregistrement ; discret sinon. À la fin, la feuille de partage s'ouvre toute seule.
            clignotement?.cancel()
            if (actif) {
                icone.background = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(Color.parseColor("#DC2626")) }
                clignotement = ObjectAnimator.ofFloat(icone, "alpha", 1f, 0.45f).apply { duration = 900; repeatCount = ObjectAnimator.INFINITE; repeatMode = ObjectAnimator.REVERSE; start() }
                icone.contentDescription = "Arrêter l'enregistrement d'écran et envoyer la vidéo"
            } else {
                icone.background = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(discret) }
                icone.alpha = 0.92f; icone.contentDescription = "Enregistrer l'écran pour le débogage"
                if (fichier != null) EnregistreurEcran.partager(this, fichier)
            }
        }
    }

    /** Touche de l'icône : arrête l'enregistrement en cours, ou explique puis demande l'accord d'Android pour en commencer un. */
    private fun basculerEnregistrement() {
        if (EnregistreurEcran.enCours) {
            startService(Intent(this, ServiceEnregistrementEcran::class.java).setAction(ServiceEnregistrementEcran.ACTION_ARRETER)); return
        }
        // Lot « direct » : l'explication n'est montrée qu'UNE SEULE FOIS ; ensuite le rond lance DIRECTEMENT l'enregistrement
        // (il ne reste que la fenêtre de consentement d'Android, imposée par le système à chaque enregistrement).
        val prefs = getSharedPreferences("enregistrement_ecran", Context.MODE_PRIVATE)
        val demarrer = {
            val lancer = { demandeEnregistrement.launch((getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager).createScreenCaptureIntent()) }
            if (Build.VERSION.SDK_INT >= 33) { suiteApresNotifications = lancer; demandeNotificationsEnregistrement.launch(android.Manifest.permission.POST_NOTIFICATIONS) } else lancer()
        }
        if (prefs.getBoolean("explication_vue", false)) { demarrer(); return }
        AlertDialog.Builder(this).setTitle("Enregistrer l'écran")
            .setMessage("Tout ce qui s'affiche à l'écran sera filmé (10 minutes au plus, sans le son), même sur la page de connexion.\n\n" +
                "Ne tapez pas de mot de passe ni de code secret en clair pendant l'enregistrement.\n\nLa vidéo reste sur ce téléphone : vous choisissez à qui l'envoyer à la fin ; elle est effacée au bout de 7 jours.\n\nCette explication ne sera plus affichée : ensuite, toucher le rond lance directement l'enregistrement.")
            .setPositiveButton("Commencer") { _, _ -> prefs.edit().putBoolean("explication_vue", true).apply(); demarrer() }
            .setNegativeButton("Annuler", null).show()
    }

    /** Demande l'autorisation de notifier (Android 13 et plus) quand l'utilisateur réactive le réglage. */
    fun demanderAutorisationNotifications() { if (Build.VERSION.SDK_INT >= 33) demandeNotifications.launch(android.Manifest.permission.POST_NOTIFICATIONS) }

    /** Page de ShuyahStore demandée par une notification (ex. « mes-applications »), ou la page d'accueil. */
    /**
     * Connexion par Google : le navigateur du téléphone rappelle « shuyahstore://google?code=… » (ou « ?erreur=… », « ?lie=1 »).
     * On transforme ce rappel en page du site « /connexion-google?… », qui échange le code contre la session. Rend null si l'intention n'est pas ce rappel.
     */
    private fun urlRetourGoogle(i: Intent?): String? {
        val d = i?.data ?: return null
        if (d.scheme != "shuyahstore" || d.host != "google") return null
        return adresseSite.buildUpon().path("/connexion-google").encodedQuery(d.encodedQuery ?: "").build().toString()
    }

    // ---- Lot 85 : APK partagé vers ShuyahStore (« Partager » / « Ouvrir avec » : WhatsApp, Fichiers, navigateur…)
    private var apkPartage: String = ""

    /** Rend (une seule fois) le résultat de la lecture de l'APK partagé, au site qui le demande. */
    fun prendreApkPartage(): String { val r = apkPartage; if (!r.contains("\"encours\"")) apkPartage = ""; return r }

    /** Vrai si l'intention est un APK partagé : on le lit tout de suite (en arrière-plan) puis la page « Contrôler » est ouverte. */
    private fun traiterApkPartage(i: Intent?): Boolean {
        val uri: Uri = when (i?.action) {
            Intent.ACTION_SEND -> (if (Build.VERSION.SDK_INT >= 33) i.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java) else @Suppress("DEPRECATION") i.getParcelableExtra(Intent.EXTRA_STREAM)) ?: return false
            Intent.ACTION_VIEW -> i.data?.takeIf { it.scheme == "content" || it.scheme == "file" } ?: return false
            else -> return false
        }
        if (uri.scheme == "file") { apkPartage = JSONObject().put("erreur", "Android n'autorise plus la lecture directe de ce fichier : partagez-le depuis l'application Fichiers.").toString(); return true }
        apkPartage = JSONObject().put("encours", true).toString()
        Thread {
            val r = Installeur.analyserApkPartage(this, uri)
            runOnUiThread { apkPartage = r.toString(); if (::web.isInitialized) web.evaluateJavascript("window.dispatchEvent(new Event('apk-partage'))", null) }
        }.start()
        return true
    }

    private fun pageDemandee(i: Intent?): String {
        urlRetourGoogle(i)?.let { return it }
        if (i?.action == Intent.ACTION_SEND || i?.action == Intent.ACTION_VIEW) { if (traiterApkPartage(i)) return adresseSite.toString().trimEnd('/') + "/controler?partage=1" }
        val chemin = i?.getStringExtra(MajNotifications.EXTRA_OUVRIR)?.trim('/')?.takeIf { it.matches(Regex("[a-z0-9-]+")) }
        return if (chemin != null) adresseSite.toString().trimEnd('/') + "/" + chemin else adresseSite.toString()
    }

    /** Vrai pour une page de ShuyahStore (site ou API) : seules celles-ci restent dans la fenêtre et peuvent appeler le pont. */
    private fun estShuyahStore(u: Uri): Boolean {
        val h = u.host ?: return false
        val local = h == "10.0.2.2" || h == "localhost" || h == "127.0.0.1"       // essais locaux seulement
        return (u.scheme == "https" || (local && u.scheme == "http")) && (h == adresseSite.host || h == adresseApi.host)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        progression = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; visibility = View.GONE }
        // Bande bleu nuit sous la barre d'état, puis le site
        val bandeHaut = View(this).apply { setBackgroundColor(Color.parseColor("#0A1E3D")) }
        val zoneSite = FrameLayout(this).apply {
            addView(web, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            addView(progression, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 8))
        }
        val racine = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#F7F4EE"))
            addView(bandeHaut, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0))
            addView(zoneSite, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        }
        setContentView(racine)
        if (BuildConfig.ENREGISTREMENT_ECRAN) installerIconeEnregistrement(zoneSite)   // débogage : icône discrète d'enregistrement vidéo
        WindowCompat.getInsetsController(window, racine).isAppearanceLightStatusBars = false
        ViewCompat.setOnApplyWindowInsetsListener(racine) { vue, insets ->
            val barres = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime())
            bandeHaut.layoutParams = bandeHaut.layoutParams.apply { height = insets.getInsets(WindowInsetsCompat.Type.statusBars()).top }
            vue.setPadding(barres.left, 0, barres.right, barres.bottom)
            WindowInsetsCompat.CONSUMED
        }

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            cacheMode = WebSettings.LOAD_DEFAULT
            userAgentString = userAgentString + " ShuyahStoreAndroid/" + BuildConfig.VERSION_NAME
        }
        // Le site et l'API ont deux adresses différentes : le cookie de session de l'API doit être accepté
        CookieManager.getInstance().apply { setAcceptCookie(true); setAcceptThirdPartyCookies(web, true) }
        web.addJavascriptInterface(Pont(this), "ShuyahStoreAndroid")

        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                if (estShuyahStore(u) || u.scheme == "file" || u.scheme == "about") return false
                ouvrirAilleurs(u); return true
            }
            override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) { progression.visibility = View.VISIBLE }
            override fun onPageFinished(view: WebView, url: String?) { progression.visibility = View.GONE }
            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) view.loadUrl("file:///android_asset/hors_ligne.html")
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView, nouveau: Int) { progression.progress = nouveau }
            override fun onShowFileChooser(vue: WebView, rappel: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                choixFichier?.onReceiveValue(null); choixFichier = rappel
                return try { selecteurFichier.launch(params.createIntent()); true } catch (e: ActivityNotFoundException) { choixFichier = null; false }
            }
        }
        // Fichiers que le site veut faire enregistrer (clé de signature, codes de secours) : une fenêtre intégrée ne sait pas les enregistrer
        web.setDownloadListener { url, _, _, _, _ ->
            if (url.startsWith("http")) ouvrirAilleurs(Uri.parse(url))
            else Toast.makeText(this, "Pour enregistrer ce fichier, ouvrez ShuyahStore dans le navigateur du téléphone.", Toast.LENGTH_LONG).show()
        }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (web.canGoBack()) web.goBack() else finish() }
        })

        if (savedInstanceState != null) web.restoreState(savedInstanceState) else web.loadUrl(pageDemandee(intent))
        // Notifications de mise à jour : tâche planifiée (si le réglage est actif) et demande d'autorisation la première fois
        if (MajNotifications.actif(this)) {
            MajNotifications.planifier(this)
            if (Build.VERSION.SDK_INT >= 33 && !MajNotifications.peutNotifier(this) && !MajNotifications.permissionDemandee(this)) {
                MajNotifications.permissionMarquee(this); demandeNotifications.launch(android.Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    private fun ouvrirAilleurs(u: Uri) {
        try { startActivity(Intent(Intent.ACTION_VIEW, u)) } catch (_: ActivityNotFoundException) { Toast.makeText(this, "Aucune application pour ouvrir ce lien.", Toast.LENGTH_SHORT).show() }
    }

    // ------------------------------------------------------------------ résultat d'une installation (envoyé par Android)
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        urlRetourGoogle(intent)?.let { web.loadUrl(it) }                                          // retour de Google (l'application était déjà ouverte)
        if (intent.action == Intent.ACTION_SEND || intent.action == Intent.ACTION_VIEW) { if (traiterApkPartage(intent)) web.loadUrl(adresseSite.toString().trimEnd('/') + "/controler?partage=1") }
        if (intent.hasExtra(MajNotifications.EXTRA_OUVRIR)) web.loadUrl(pageDemandee(intent))      // clic sur la notification de mise à jour
    }

    /** Installation qui attend la confirmation de l'utilisateur : de quoi rouvrir la fenêtre d'Android ou abandonner. */
    private class Attente(val rappel: String, val session: Int, val confirmation: Intent, val depuis: Long = SystemClock.elapsedRealtime())
    private var attente: Attente? = null
    private var question: AlertDialog? = null
    private var visible = false

    /** Lit les réponses d'Android reçues par `ResultatInstallation` (seulement quand la fenêtre est visible). */
    private fun lireResultats() { if (visible) ResultatInstallation.prendre().forEach { traiterResultatInstallation(it) } }

    private fun traiterResultatInstallation(intent: Intent) {
        val rappel = intent.getStringExtra(Installeur.EXTRA_RAPPEL) ?: return
        val paquet = intent.getStringExtra(Installeur.EXTRA_PAQUET).orEmpty()
        val statut = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
        // La réponse d'une ancienne demande abandonnée ne doit pas effacer l'attente de la demande en cours
        if (statut != PackageInstaller.STATUS_PENDING_USER_ACTION && attente?.rappel == rappel) { attente = null; question?.dismiss(); question = null }
        when (statut) {
            // Android veut la confirmation de l'utilisateur : on ouvre SA fenêtre (« Voulez-vous installer cette application ? »)
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION")
                val confirmation = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java) else intent.getParcelableExtra(Intent.EXTRA_INTENT)
                if (confirmation == null) { retour(rappel, JSONObject().put("erreur", "Confirmation d'installation indisponible.")); return }
                attente = Attente(rappel, intent.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, -1), confirmation)
                ouvrirConfirmation()
            }
            PackageInstaller.STATUS_SUCCESS -> { Installeur.suivre(this, paquet); retour(rappel, JSONObject().put("ok", true)) }
            PackageInstaller.STATUS_FAILURE_ABORTED -> retour(rappel, JSONObject().put("annule", true))
            else -> {
                val raison = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "raison inconnue"
                val message = if (raison.contains("VERIFICATION")) "La vérification d'Android (Google Play Protect) n'a pas abouti ou a refusé l'application. " +
                    "Vérifiez la connexion Internet, réessayez et patientez jusqu'à 3 minutes. Si elle recommence : Play Store → votre photo → Play Protect."
                    else "Android a refusé l'installation : $raison"
                retour(rappel, JSONObject().put("erreur", message))
            }
        }
    }

    /** La fenêtre d'Android est ouverte dans SA PROPRE pile : revenir dans ShuyahStore ne la détruit plus. */
    private fun ouvrirConfirmation() {
        val a = attente ?: return
        try { startActivity(Intent(a.confirmation).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); JournalMaj.noter(this, "Demande ${a.session} : fenêtre de confirmation d'Android ouverte (${a.confirmation.component?.packageName ?: a.confirmation.`package`})") }
        catch (e: Exception) { JournalMaj.noter(this, "Demande ${a.session} : ouverture de la confirmation impossible : ${e.message}"); attente = null; retour(a.rappel, JSONObject().put("erreur", "Confirmation d'installation impossible : " + (e.message ?: "erreur"))) }
    }

    /**
     * La fenêtre d'Android se ferme dès que l'utilisateur confirme : Android VÉRIFIE ensuite l'application (Play Protect), parfois plusieurs
     * minutes. La rouvrir tout de suite lançait une vérification de plus à chaque fois (constaté dans le journal d'une tablette le 02/01/2027).
     * On dit donc d'attendre, et on ne propose de rouvrir qu'après DELAI_VERIFICATION sans réponse.
     */
    private fun rappelerConfirmation() {
        val a = attente ?: return
        val reste = DELAI_VERIFICATION - (SystemClock.elapsedRealtime() - a.depuis)
        if (reste > 0) Toast.makeText(this, "Android vérifie l'application : patientez, jusqu'à 3 minutes.", Toast.LENGTH_LONG).show()
        web.removeCallbacks(proposerDeRouvrir)
        web.postDelayed(proposerDeRouvrir, maxOf(reste, 2_000L))
    }

    private val proposerDeRouvrir = Runnable {
            val a = attente
            if (a == null || !visible || verrouEnCours || question?.isShowing == true) return@Runnable
            if (packageManager.packageInstaller.getSessionInfo(a.session) == null) return@Runnable
            JournalMaj.noter(this, "Demande ${a.session} : retour dans ShuyahStore, installation toujours en attente")
            question = AlertDialog.Builder(this).setTitle("⚠️ Installation en attente")
                .setMessage("Android n'a toujours pas répondu après 3 minutes. Si vous n'avez pas confirmé (ou saisi votre code PIN), rouvrez sa fenêtre ; sinon patientez ou annulez.")
                .setPositiveButton("↗ Rouvrir la fenêtre") { _, _ -> JournalMaj.noter(this, "Choix : rouvrir la fenêtre"); ouvrirConfirmation() }
                .setNeutralButton("⏳ Patienter", null)
                .setNegativeButton("✖ Annuler") { _, _ ->
                    JournalMaj.noter(this, "Choix : annuler la demande ${a.session}")
                    attente = null
                    try { packageManager.packageInstaller.abandonSession(a.session) } catch (_: Exception) {}
                    retour(a.rappel, JSONObject().put("annule", true))
                }
                .show()
    }

    override fun onPause() { web.removeCallbacks(proposerDeRouvrir); visible = false; if (attente != null) JournalMaj.noter(this, "ShuyahStore passe au second plan"); super.onPause() }

    // ------------------------------------------------------------------ désinstallation (Android demande confirmation)
    private var desinstallationEnCours: Pair<String, String>? = null      // (numéro de rappel, paquet)

    fun desinstaller(id: String, paquet: String) {
        if (Installeur.versionInstallee(this, paquet) == null) { retour(id, JSONObject().put("ok", true)); return }
        try { desinstallationEnCours = id to paquet; startActivity(Intent(Intent.ACTION_DELETE, Uri.parse("package:$paquet"))) }
        catch (e: Exception) { desinstallationEnCours = null; retour(id, JSONObject().put("erreur", "Désinstallation impossible : " + (e.message ?: "erreur"))) }
    }

    // ------------------------------------------------------------------ verrou par empreinte (si l'utilisateur l'a activé)
    private var derniereOuverture = 0L
    private var verrouEnCours = false
    private fun verrouiller() {
        if (verrouEnCours || !Verrou.actif(this)) { web.visibility = View.VISIBLE; return }
        // Retour dans la minute (installation confirmée, fichier choisi…) : pas de nouvelle demande
        if (derniereOuverture != 0L && System.currentTimeMillis() - derniereOuverture < 60_000) { web.visibility = View.VISIBLE; return }
        verrouEnCours = true; web.visibility = View.INVISIBLE
        Verrou.verifier(this, "Ouvrir ShuyahStore", "Posez votre doigt pour continuer",
            surOk = { verrouEnCours = false; derniereOuverture = System.currentTimeMillis(); web.visibility = View.VISIBLE; rappelerConfirmation() },
            surEchec = { message -> verrouEnCours = false; Toast.makeText(this, "ShuyahStore est verrouillé : $message", Toast.LENGTH_LONG).show(); finish() })
    }
    override fun onStop() { super.onStop(); if (!verrouEnCours) derniereOuverture = System.currentTimeMillis() }
    override fun onStart() { super.onStart(); verrouiller() }

    override fun onResume() {
        super.onResume()
        visible = true
        if (attente != null) JournalMaj.noter(this, "ShuyahStore revient au premier plan")
        ResultatInstallation.auChangement = { runOnUiThread { lireResultats() } }
        lireResultats()
        rappelerConfirmation()
        Presence.signaler(this)                                           // règle 4 : présence auprès de SAWALI
        // Retour de la fenêtre de désinstallation d'Android : l'application a-t-elle vraiment été retirée ?
        desinstallationEnCours?.let { (id, paquet) ->
            desinstallationEnCours = null
            retour(id, if (Installeur.versionInstallee(this, paquet) == null) JSONObject().put("ok", true) else JSONObject().put("annule", true))
        }
    }
    override fun onSaveInstanceState(sortie: Bundle) { super.onSaveInstanceState(sortie); web.saveState(sortie) }
    override fun onDestroy() { ResultatInstallation.auChangement = null; question?.dismiss(); EnregistreurEcran.auChangement = null; clignotement?.cancel(); web.destroy(); super.onDestroy() }

    /** Recharge le site (bouton « Réessayer » de la page « Pas de connexion »). */
    fun recharger() { web.loadUrl(adresseSite.toString()) }

    /** Envoie une réponse au site : window.shuyahRetour[id](json). Texte échappé par JSONObject.quote, jamais concaténé tel quel. */
    fun retour(id: String, json: JSONObject) {
        val script = "window.shuyahRetour && window.shuyahRetour[${JSONObject.quote(id)}] && window.shuyahRetour[${JSONObject.quote(id)}](${JSONObject.quote(json.toString())});"
        runOnUiThread { web.evaluateJavascript(script, null) }
    }

    /** Progression d'un téléchargement : window.shuyahProgres(id, pourcentage). */
    fun progres(id: String, pourcentage: Int) {
        runOnUiThread { web.evaluateJavascript("window.shuyahProgres && window.shuyahProgres(${JSONObject.quote(id)}, $pourcentage);", null) }
    }
}
