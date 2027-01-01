package com.shuyah.store

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * RÉPONSE D'ANDROID à une installation (version 1.15). Elle arrive ici même quand ShuyahStore n'est pas au premier plan, et n'ouvre ni ne ferme
 * aucune fenêtre : la fenêtre principale la lit quand elle est visible. Avant, la réponse relançait la fenêtre principale, ce qui pouvait
 * détruire la fenêtre de confirmation (ou de code PIN) d'Android posée au-dessus : l'écran restait alors bloqué sur « Patientez… ».
 */
class ResultatInstallation : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        synchronized(recues) { recues.add(i) }
        auChangement?.invoke()
    }

    companion object {
        private val recues = ArrayList<Intent>()
        /** Posé par la fenêtre principale tant qu'elle est visible. */
        var auChangement: (() -> Unit)? = null
        /** Rend les réponses pas encore traitées, et les oublie. */
        fun prendre(): List<Intent> = synchronized(recues) { val r = ArrayList(recues); recues.clear(); r }
    }
}
