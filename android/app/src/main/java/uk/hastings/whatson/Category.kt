package uk.hastings.whatson

enum class Group(val label: String, val color: Long) {
    PUB("Pubs & social", 0xFFF2B84B),
    MUSIC("Music", 0xFFB79CFF),
    STAGE("Stage & film", 0xFFFF8FA3),
    ACTIVE("Active & outdoors", 0xFF7ED492),
    MAKE("Make & learn", 0xFF7DB8FF),
    CALM("Wellbeing", 0xFF6FD6CF),
    SEASON("Festivals & seasonal", 0xFFFF9D66),
}

/** [key] matches events.json; [tag] is the short form shown in the widget. */
enum class Category(val key: String, val label: String, val tag: String, val group: Group) {
    PUB_QUIZ("pub-quiz", "Pub quizzes", "Quiz", Group.PUB),
    SOCIAL("social", "Social meetups", "Social", Group.PUB),
    FUN("fun", "Fun & quirky one-offs", "Fun", Group.PUB),
    LIVE_MUSIC("live-music", "Live music & gigs", "Music", Group.MUSIC),
    ELECTRONIC("electronic", "Club nights / electronic music", "Club", Group.MUSIC),
    THEATRE("theatre", "Theatre & performance", "Theatre", Group.STAGE),
    COMEDY("comedy", "Comedy", "Comedy", Group.STAGE),
    FILM("film-industry", "Film talks, Q&As, festivals, networking", "Film", Group.STAGE),
    RUNNING("running", "Running clubs & runs", "Run", Group.ACTIVE),
    EXERCISE("exercise", "Fitness & exercise classes", "Fitness", Group.ACTIVE),
    DANCE("dance", "Dance", "Dance", Group.ACTIVE),
    WALKING("hills-walking", "Walks & hikes", "Walk", Group.ACTIVE),
    VOLUNTEERING("volunteering", "Volunteering & conservation", "Volunteer", Group.ACTIVE),
    ART("art-classes", "Art & craft classes", "Art", Group.MAKE),
    MAKING("making", "Repair cafés, workshops, practical skills", "Making", Group.MAKE),
    WRITING("writing", "Writing groups", "Writing", Group.MAKE),
    BOOKS("book-clubs", "Book clubs & literary events", "Books", Group.MAKE),
    IDEAS("ideas", "Talks, philosophy cafés, psychology, astrology", "Ideas", Group.MAKE),
    WELLBEING("wellbeing", "Yoga, meditation, wellbeing", "Wellbeing", Group.CALM),
    FESTIVE("family-festive", "Festivals & seasonal", "Seasonal", Group.SEASON);

    companion object {
        private val byKey = entries.associateBy { it.key }
        fun of(key: String): Category? = byKey[key]
    }
}
