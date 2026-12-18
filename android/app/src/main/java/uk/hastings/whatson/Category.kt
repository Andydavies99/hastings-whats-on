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

/**
 * [key] matches events.json; [tag] is the short form shown in the widget. [searchWords] also find the
 * category in search, so they must fit every event in it ("yoga" does not fit all of Wellbeing).
 */
enum class Category(
    val key: String, val label: String, val tag: String, val group: Group, val searchWords: String = "",
) {
    PUB_QUIZ("pub-quiz", "Pub quizzes", "Quiz", Group.PUB, "quizzes trivia"),
    SOCIAL("social", "Social meetups", "Social", Group.PUB, "meetups"),
    FUN("fun", "Fun & quirky one-offs", "Fun", Group.PUB),
    LIVE_MUSIC("live-music", "Live music & gigs", "Music", Group.MUSIC, "gigs concerts bands"),
    ELECTRONIC("electronic", "Club nights / electronic music", "Club", Group.MUSIC, "club nights djs"),
    THEATRE("theatre", "Theatre & performance", "Theatre", Group.STAGE, "plays shows"),
    COMEDY("comedy", "Comedy", "Comedy", Group.STAGE, "comedians"),
    FILM("film-industry", "Film talks, Q&As, festivals, networking", "Film", Group.STAGE, "films movies"),
    RUNNING("running", "Running clubs & runs", "Run", Group.ACTIVE, "runs runners jogging"),
    EXERCISE("exercise", "Fitness & exercise classes", "Fitness", Group.ACTIVE, "fitness classes keep fit"),
    DANCE("dance", "Dance", "Dance", Group.ACTIVE, "dancing"),
    WALKING("hills-walking", "Walks & hikes", "Walk", Group.ACTIVE, "walks hikes hiking"),
    VOLUNTEERING("volunteering", "Volunteering & conservation", "Volunteer", Group.ACTIVE, "volunteers"),
    ART("art-classes", "Art & craft classes", "Art", Group.MAKE, "arts crafts"),
    MAKING("making", "Repair cafés, workshops, practical skills", "Making", Group.MAKE, "workshops"),
    WRITING("writing", "Writing groups", "Writing", Group.MAKE, "writers"),
    BOOKS("book-clubs", "Book clubs & literary events", "Books", Group.MAKE, "books"),
    IDEAS("ideas", "Talks, philosophy cafés, psychology, astrology", "Ideas", Group.MAKE, "talks"),
    WELLBEING("wellbeing", "Yoga, meditation, wellbeing", "Wellbeing", Group.CALM),
    FESTIVE("family-festive", "Festivals & seasonal", "Seasonal", Group.SEASON, "seasonal festivals");

    companion object {
        private val byKey = entries.associateBy { it.key }
        fun of(key: String): Category? = byKey[key]
    }
}
