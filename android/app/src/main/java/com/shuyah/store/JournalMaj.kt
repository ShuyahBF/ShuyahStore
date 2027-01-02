package com.shuyah.store

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.content.FileProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * JOURNAL DES MISES À JOUR (version 1.16), activé ou non dans « Réglages ».
 *
 * Chaque étape d'une installation est notée avec son heure : téléchargement, contrôles, demande à Android, réponse d'Android.
 * Le fichier reste sur le téléphone ; l'utilisateur le PARTAGE lui-même. Il ne contient ni nom, ni numéro, ni mot de passe, ni jeton.
 * Pour un développeur WinDev : un « fAjouteTexte » dans un fichier, borné à 400 Ko.
 */
object JournalMaj {
    private const val FICHIER = "reglages"
    private const val CLE = "journal_maj"
    private const val TAILLE_MAX = 400_000L

    fun actif(c: Context): Boolean = c.getSharedPreferences(FICHIER, Context.MODE_PRIVATE).getBoolean(CLE, false)

    fun definirActif(c: Context, actif: Boolean) {
        c.getSharedPreferences(FICHIER, Context.MODE_PRIVATE).edit().putBoolean(CLE, actif).apply()
        if (actif) noter(c, "Journal activé · ${appareil(c)}")
    }

    private fun appareil(c: Context): String =
        "ShuyahStore ${BuildConfig.VERSION_NAME} · ${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT}) · " +
        "installation autorisée : ${if (Build.VERSION.SDK_INT < 26 || c.packageManager.canRequestPackageInstalls()) "oui" else "NON"} · " +
        "espace libre : ${c.cacheDir.usableSpace / 1_048_576} Mo"

    private fun fichier(c: Context): File = File(File(c.filesDir, "journal").apply { mkdirs() }, "journal-mises-a-jour.txt")

    /** Ajoute une ligne datée (rien si le journal est désactivé). Ne fait jamais échouer l'installation. */
    @Synchronized
    fun noter(c: Context, ligne: String) {
        if (!actif(c)) return
        runCatching {
            val f = fichier(c)
            if (f.length() > TAILLE_MAX) f.writeText(f.readText().takeLast((TAILLE_MAX / 2).toInt()))
            f.appendText(SimpleDateFormat("dd/MM/yyyy HH:mm:ss.SSS", Locale.FRANCE).format(Date()) + "  " + ligne.replace('\n', ' ') + "\n")
        }
    }

    fun lignes(c: Context): Int = runCatching { fichier(c).readLines().size }.getOrDefault(0)

    @Synchronized
    fun effacer(c: Context) { runCatching { fichier(c).delete() } }

    /** Feuille « Partager avec… » d'Android pour le journal. Rend faux si le journal est vide. */
    fun partager(a: Activity): Boolean {
        val f = fichier(a)
        if (f.length() == 0L) return false
        noter(a, "Export du journal · ${appareil(a)}")
        return runCatching {
            val adresse = FileProvider.getUriForFile(a, "${a.packageName}.fichiers", f)
            val envoi = Intent(Intent.ACTION_SEND).apply {
                type = "text/plain"; putExtra(Intent.EXTRA_STREAM, adresse)
                putExtra(Intent.EXTRA_SUBJECT, "Journal des mises à jour ShuyahStore")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            a.startActivity(Intent.createChooser(envoi, "Partager le journal").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
        }.isSuccess
    }
}
