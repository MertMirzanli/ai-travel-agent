"""Interface texts in English and Turkish: key -> (en, tr)."""
import datetime

LANGUAGES = ("en", "tr")

STRINGS: dict[str, tuple[str, str]] = {
    # Navigation and account
    "nav_plan": ("Plan a trip", "Gezi planla"),
    "nav_trips": ("My trips", "Gezilerim"),
    "nav_destinations": ("Destinations", "Yerler"),
    "switch_language": ("Türkçe", "English"),
    "sign_in": ("Sign in", "Giriş yap"),
    "sign_in_google": ("Sign in with Google", "Google ile giriş yap"),
    "sign_out": ("Sign out", "Çıkış yap"),
    "account": ("Account", "Hesap"),
    "wall_trips_title": ("Sign in to see your trips", "Gezilerini görmek için giriş yap"),
    "wall_trips_text": (
        "Plans you make while signed in are kept here. You can open, change and share them from any device.",
        "Giriş yaptıktan sonra yaptığın planlar burada durur. Her cihazdan açabilir, değiştirebilir, paylaşabilirsin.",
    ),
    "wall_destinations_title": ("Sign in to see destinations", "Yerleri görmek için giriş yap"),
    "wall_destinations_text": (
        "Photos and notes from people who planned trips here, one page per place. Names are shown, so it is for members only.",
        "Buradan gezi planlamış kişilerin fotoğrafları ve notları, her yer için ayrı sayfada. İsimler göründüğü için sadece üyelere açık.",
    ),
    # Home
    "home_title": ("Your trip, planned while the kettle boils.", "Çay demlenene kadar gezi planın hazır."),
    "home_text": (
        "Say where you want to go and what you can spend. You get a day-by-day plan, a map and an estimated budget.",
        "Nereye gideceğini ve bütçeni yaz. Gün gün planı, haritayı ve tahmini bütçeyi çıkarır.",
    ),
    "open_plan": ("Back to your {place} plan", "{place} planına dön"),
    "sample_title": ("Five days in Tokyo for 2,000 euros", "2.000 euro ile beş gün Tokyo"),
    "sample_text": (
        "From a plan this app made for one person leaving from Istanbul. The AI estimated the amounts.",
        "Uygulamanın İstanbul çıkışlı, bir kişilik gezi için hazırladığı plandan. Tutarlar yapay zekânın tahminidir.",
    ),
    "sample_open": ("See the whole plan", "Planın tamamına bak"),
    "sample_note": ("This is an example plan.", "Bu örnek bir plan."),
    "sample_own": ("Plan your own trip", "Kendi gezini planla"),
    "how_1_title": ("Describe the trip", "Geziyi anlat"),
    "how_1_text": (
        "Route, dates, number of travelers, budget and what you want to do.",
        "Rota, tarih, kişi sayısı, bütçe ve ne yapmak istediğin.",
    ),
    "how_2_title": ("Get the plan", "Planı çıkarsın"),
    "how_2_text": (
        "A day-by-day itinerary, a map and an estimated budget by category.",
        "Gün gün plan, harita ve kalem kalem tahmini bütçe.",
    ),
    "how_3_title": ("Book it yourself", "Rezervasyonu sen yap"),
    "how_3_text": (
        "Flight and hotel searches open with your dates filled in. You pay on their site.",
        "Uçuş ve otel aramaları tarihlerin girilmiş halde açılır. Ödemeyi o sitelerde yaparsın.",
    ),
    "ideas_title": ("Where to next?", "Nereye gitsem?"),
    "idea_pick": ("Choose {place}", "{place} seç"),
    "idea_picked": ("{place} is in the form at the top.", "{place} yukarıdaki forma yazıldı."),
    "photo_credits": ("Photos (Wikimedia Commons)", "Fotoğraflar (Wikimedia Commons)"),
    # Planner form
    "origin": ("From", "Nereden"),
    "origin_hint": ("City", "Şehir yaz"),
    "destination": ("To", "Nereye"),
    "destination_hint": ("City", "Şehir yaz"),
    "departure": ("Departure", "Gidiş"),
    "days": ("Days", "Gün"),
    "travelers": ("Travelers", "Kişi"),
    "budget": ("Total budget", "Toplam bütçe"),
    "currency": ("Currency", "Para birimi"),
    "more_options": ("Travel style and interests", "Tarz ve ilgi alanları"),
    "style": ("Travel style", "Seyahat tarzı"),
    "interests_label": ("What are you into?", "Nelerden hoşlanırsın?"),
    "generate": ("Create plan", "Planı oluştur"),
    "need_destination": ("Please enter a destination.", "Nereye gideceğini yaz."),
    "need_origin": (
        "Please enter your departure city. The flight estimate depends on it.",
        "Nereden gideceğini yaz. Uçuş tahmini buna göre yapılıyor.",
    ),
    "guest_note": (
        "No account needed to plan or to ask your friends. If you sign in later, the plan moves to My trips.",
        "Plan yapmak ve arkadaşlarına sormak için hesap gerekmez. Sonradan giriş yaparsan plan Gezilerim'e taşınır.",
    ),
    "guest_limit": (
        "The limit for planning without an account is reached. Sign in to continue.",
        "Hesapsız kullanım sınırına ulaşıldı. Devam etmek için giriş yap.",
    ),
    # Live progress
    "working": ("Working on your plan", "Planın hazırlanıyor"),
    "done": ("Done", "Tamamlandı"),
    "failed": ("Stopped", "Durdu"),
    "step_first": ("Deciding what to look up", "Hangi bilgilerin gerektiğine karar veriyor"),
    "step_next": ("Working with the results", "Gelen sonuçlarla devam ediyor"),
    "step_get_exchange_rate": ("Getting the latest exchange rate", "Güncel döviz kurunu alıyor"),
    "step_get_climate_normals": ("Checking past weather records", "Geçmiş hava kayıtlarına bakıyor"),
    "step_search_travel_guide": ("Reading the travel guide", "Gezi rehberine bakıyor"),
    "step_locate_places": ("Finding the sights on the map", "Gezilecek yerleri haritada buluyor"),
    "step_calculate_travel_budget": ("Adding up the budget", "Bütçeyi topluyor"),
    "step_find_venues": ("Looking for places to eat near the sights", "Durakların yakınında yemek yiyecek yer arıyor"),
    "step_coordinator": ("Coordinator: making the outline and giving out the work", "Koordinatör: taslağı çıkarıyor, işi dağıtıyor"),
    "step_route": ("Route agent: checking the sights on the map", "Rota agent'ı: durakları haritada kontrol ediyor"),
    "step_guide": ("Guide agent: looking for local advice", "Rehber agent'ı: yerel öneriler arıyor"),
    "step_budget": ("Budget agent: pricing the trip", "Bütçe agent'ı: geziyi fiyatlandırıyor"),
    "step_writer": ("Writer: putting the plan together", "Yazar: planı bir araya getiriyor"),
    "step_coach": ("Coach: noting what to do better next time", "Koç: bir sonraki plan için ders çıkarıyor"),
    "step_check": ("Checking the plan", "Planı kontrol ediyor"),
    "step_fix": ("Correcting what the check found", "Kontrolde çıkan eksikleri düzeltiyor"),
    "step_retry": ("Gemini didn't respond, trying again ({detail}/3)", "Gemini yanıt vermedi, tekrar deniyor ({detail}/3)"),
    "plan_failed": ("Could not create the plan.", "Plan oluşturulamadı."),
    "plan_failed_hint": (
        "Wait a minute and try again. If it keeps failing, the Gemini quota may be used up.",
        "Bir dakika bekleyip tekrar dene. Devam ederse Gemini kotası dolmuş olabilir.",
    ),
    "refine_failed": ("Could not update the plan.", "Plan güncellenemedi."),
    # Plan
    "saved": ("Saved to My trips", "Gezilerim'e kaydedildi"),
    "not_saved": (
        "The plan is ready but could not be saved to My trips. Download it to keep it.",
        "Plan hazır ama Gezilerim'e kaydedilemedi. Kaybetmemek için indir.",
    ),
    "guest_not_saved": (
        "This plan stays in this browser for a day at most. Sign in to keep it and open it on any device.",
        "Bu plan bu tarayıcıda en fazla bir gün durur. Kalıcı olsun ve her cihazdan açılsın istersen giriş yap.",
    ),
    "guest_shared": (
        "This plan is in My trips, but only in this browser. Sign in to open it on other devices too.",
        "Bu plan Gezilerim'de, ama yalnızca bu tarayıcıda. Başka cihazlardan da açmak istersen giriş yap.",
    ),
    "sign_in_save": ("Sign in and save", "Giriş yap ve kaydet"),
    "over_budget": (
        "This trip does not fit your budget. Realistic estimate: {total}. Your budget: {budget}.",
        "Bu gezi bütçene sığmıyor. Gerçekçi tahmin: {total}. Senin bütçen: {budget}.",
    ),
    "over_budget_hint": (
        "Try fewer days, another date or a closer place, or type \"make it cheaper\" in the box above.",
        "Gün sayısını azaltmayı, başka tarih veya daha yakın bir yer seçmeyi ya da yukarıdaki kutuya \"daha ucuz yap\" yazmayı dene.",
    ),
    "unknown_destination": (
        "We couldn't find a place called \"{place}\". Check the spelling, or add the country.",
        "\"{place}\" adında bir yer bulamadık. Yazımını kontrol et ya da ülkesini de ekle.",
    ),
    # Asking friends about the plan
    "ask_title": ("Ask your friends", "Arkadaşlarına sor"),
    "ask_text": (
        "Make a link and send it. They say whether the dates work and which places they want to see, and their answers show up here. "
        "Nobody needs an account, you included.",
        "Bir link oluşturup gönder. Tarih uyuyor mu, hangi yerleri istiyorlar, seçsinler. Cevaplar buraya düşer. "
        "Ne senin ne onların hesap açması gerekir.",
    ),
    "ask_create": ("Make a link", "Link oluştur"),
    "ask_privacy": (
        "Anyone with the link sees the plan, its dates and its budget. Only you can change the plan.",
        "Linki alan herkes planı, tarihleri ve bütçeyi görür. Planı yalnızca sen değiştirebilirsin.",
    ),
    "ask_failed": ("Could not make the link. Try again in a moment.", "Link oluşturulamadı. Birazdan tekrar dene."),
    "ask_send": (
        "Send this link to your friends. It always opens the latest version of the plan. Deleting the trip in My trips closes it.",
        "Bu linki arkadaşlarına gönder. Link hep planın son hâlini açar. Geziyi Gezilerim'den silersen link de kapanır.",
    ),
    "ask_whatsapp": ("Send on WhatsApp", "WhatsApp'tan gönder"),
    "ask_message": (
        "Our {place} plan. Do the dates work for you, and which places do you want to see? {link}",
        "{place} planımız. Tarih sana uyuyor mu, hangi yerleri istersin? {link}",
    ),
    "friends_none": ("No answers yet. They will show up here.", "Henüz cevap yok. Gelince burada görünür."),
    "dates_ask": ("Do the dates work? {dates}", "Tarih uyuyor mu? {dates}"),
    "dates_yes": ("Yes", "Uyuyor"),
    "dates_no": ("No", "Uymuyor"),
    "dates_fit": ("Works for", "Uyuyor"),
    "dates_clash": ("Doesn't work for", "Uymuyor"),
    "dates_clash_note": ("The dates don't work for most of your friends.", "Bu tarih arkadaşlarının çoğuna uymuyor."),
    "dates_again": ("Plan again with other dates", "Başka tarihle yeniden planla"),
    "dates_pick": ("Choose the new dates. The new plan gets its own link.", "Yeni tarihi seç. Yeni planın kendi linki olur."),
    "shared_note": ("Someone shared this plan with you.", "Bu plan seninle paylaşıldı."),
    "shared_ask": ("Say what you think", "Fikrini yaz"),
    # Opinions of friends on a shared plan
    "opinion_title": ("What do you think of this plan?", "Bu plana ne dersin?"),
    "opinion_text": (
        "Say whether the dates work, choose the places you want to see and add a note if you like. Everyone who has this link sees your name, choices and note.",
        "Tarihin uyup uymadığını ve görmek istediğin yerleri seç, istersen not ekle. Adını, seçimlerini ve notunu bu linki açan herkes görür.",
    ),
    "opinion_name": ("Your name", "Adın"),
    "opinion_yes": ("Want it", "İsterim"),
    "opinion_no": ("Skip it", "İstemem"),
    "opinion_comment": ("Note (optional)", "Not (isteğe bağlı)"),
    "opinion_hint": ("E.g. Day 2 is too full for me", "Örn. 2. gün bana çok dolu geldi"),
    "opinion_send": ("Send", "Gönder"),
    "opinion_resend": ("Change my answer", "Cevabımı değiştir"),
    "opinion_need_name": ("Write your name first.", "Önce adını yaz."),
    "opinion_need_text": ("Answer at least one question or write a note.", "En az bir seçim yap ya da not yaz."),
    "opinion_full": ("This plan can't take any more answers.", "Bu plan daha fazla cevap alamıyor."),
    "opinion_sent": ("Sent", "Gönderildi"),
    "opinion_failed": ("Could not send your answer.", "Cevabın gönderilemedi."),
    "friends_title_shared": ("Answers so far", "Şimdiye kadar gelen cevaplar"),
    "friends_want": ("Want it", "İsteyen"),
    "friends_skip": ("Skip it", "İstemeyen"),
    "friends_only_votes": ("answered and left no note", "cevap verdi, not bırakmadı"),
    "friends_delete": ("Delete", "Sil"),
    "friends_delete_failed": ("Could not delete the answer.", "Cevap silinemedi."),
    "friends_apply": ("Update the plan with these", "Planı bunlara göre güncelle"),
    "friends_apply_note": (
        "Places that more people skip than want are replaced. Notes are taken into account.",
        "İstemeyeni isteyeninden çok olan yerler değişir, notlar dikkate alınır.",
    ),
    "friends_settled": ("The plan fits these answers.", "Plan bu cevaplara uyuyor."),
    "friends_waiting_one": ("1 new answer from friends", "Arkadaşlarından 1 yeni cevap"),
    "friends_waiting": ("{count} new answers from friends", "Arkadaşlarından {count} yeni cevap"),
    "shared_note_ask": (
        "Your friend wants to know what you think of this trip. Have a look at the plan, then choose the places you want. No account needed.",
        "Arkadaşın bu gezi için fikrini soruyor. Plana bak, sonra istediğin yerleri seç. Hesap açman gerekmez.",
    ),
    "opinion_thanks": (
        "Your answer is in. You can change it above until the plan is settled.",
        "Cevabın ulaştı. Plan kesinleşene kadar yukarıdan değiştirebilirsin.",
    ),
    "book_wait": (
        "Some answers from friends are not in the plan yet. Settle the plan before you book.",
        "Arkadaşlarından henüz plana işlenmemiş cevap var. Rezervasyondan önce planı kesinleştir.",
    ),
    "trips_text_guest": (
        "The plans you shared from this browser. Sign in to open them on other devices too.",
        "Bu tarayıcıdan paylaştığın planlar. Başka cihazlardan da açmak istersen giriş yap.",
    ),
    "shared_missing": ("This link doesn't work. The trip may have been deleted.", "Bu link çalışmıyor. Gezi silinmiş olabilir."),
    "calendar": ("Add to calendar", "Takvime ekle"),
    "map_open": ("Open in Google Maps", "Google Maps'te aç"),
    "map_route": ("Open the route in Google Maps", "Rotayı Google Maps'te aç"),
    "sum_total": ("Total", "Toplam"),
    "sum_left": ("Left over", "Kalan"),
    "sum_over": ("Over budget by", "Bütçeyi aşan"),
    "sum_person": ("Per person", "Kişi başı"),
    "trip_from": ("From {origin}", "{origin} çıkışlı"),
    "duration_value": ("{days} days, {nights} nights", "{days} gün, {nights} gece"),
    "day_trip": ("Day trip", "Günübirlik"),
    "traveler_count": ("{count} travelers", "{count} kişi"),
    "traveler_one": ("1 traveler", "1 kişi"),
    "memory_note": ("Took your earlier trips into account: {places}", "Önceki gezilerini de dikkate aldı: {places}"),
    "map_title": ("Map", "Harita"),
    "map_note": (
        "Numbers are days. Only sights with a location on Wikipedia are shown.",
        "Numaralar günleri gösterir. Sadece Wikipedia'da konumu olan yerler var.",
    ),
    # The trip as a book
    "tripbook_title": ("Trip book", "Gezi kitabı"),
    "tripbook_teaser": (
        "Go through the trip page by page and visit the stops on a 3D map.",
        "Geziyi sayfa sayfa çevir, durakları 3D haritada gez.",
    ),
    "tripbook_open": ("Open the book", "Kitabı aç"),
    "tripbook_close": ("Close the book", "Kitabı kapat"),
    "tripbook_play": ("Play the trip", "Geziyi oynat"),
    "tripbook_pause": ("Pause", "Durdur"),
    "tripbook_back": ("Previous page", "Önceki sayfa"),
    "tripbook_next": ("Next page", "Sonraki sayfa"),
    "tripbook_cover": ("Cover", "Kapak"),
    "tripbook_end": ("Budget and tips", "Bütçe ve ipuçları"),
    "tripbook_stops": ("Stops on this day", "Bu günün durakları"),
    "tripbook_next_stop": ("Next: {place}", "Sonraki durak: {place}"),
    "tripbook_distance": ("{km} km in a straight line", "kuş uçuşu {km} km"),
    "tripbook_next_day": ("Go on to {day}", "{day} sayfasına geç"),
    "tripbook_to_end": ("Go on to the budget and tips", "Bütçe ve ipuçlarına geç"),
    "tripbook_source": ("From Wikipedia", "Wikipedia'dan"),
    "tripbook_no_map": ("The map could not be loaded.", "Harita yüklenemedi."),
    "days_title": ("Day by day", "Gün gün"),
    "budget_title": ("Estimated budget", "Tahmini bütçe"),
    "estimate_note": (
        "The AI guessed these costs. Check real prices before you book.",
        "Bu tutarları yapay zekâ tahmin etti. Rezervasyondan önce gerçek fiyatlara bak.",
    ),
    "weather_title": ("Usually {low} to {high} °C in {month}", "{month} genelde {low} ile {high} derece arası"),
    "weather_text": (
        "Average of {years}, with about {rain} mm of rain a day. This is not a forecast.",
        "{years} ortalaması, günde yaklaşık {rain} mm yağış. Hava tahmini değildir.",
    ),
    "download_pdf": ("Download PDF", "PDF indir"),
    "refine_title": ("Change this plan", "Planı değiştir"),
    "refine_hint": ('Change something, e.g. "Make day 2 more relaxed"', 'Neyi değiştireyim? Örn. "2. günü daha sakin yap"'),
    "refine_button": ("Change plan", "Planı değiştir"),
    "refine_empty": ("Type what you'd like to change first.", "Önce neyi değiştirmek istediğini yaz."),
    "trace_title": ("Agent trace", "Agent kaydı"),
    "trace_note": ("What each agent did for this plan, with every tool call and its time.", "Bu plan için hangi agent ne yaptı, hangi aracı çağırdı, ne kadar sürdü."),
    "book_title": ("Book your trip", "Rezervasyon"),
    "book_note": (
        "These open searches on Google Flights and Booking.com. This app does not book or charge anything.",
        "Google Flights ve Booking.com aramalarını açar. Bu uygulama rezervasyon yapmaz, ödeme almaz.",
    ),
    "book_flights": ("Search on Google Flights", "Google Flights'ta ara"),
    "book_hotels": ("Search on Booking.com", "Booking.com'da ara"),
    "see_memories": ("See posts about {place} →", "{place} paylaşımlarını gör →"),
    # My trips
    "trips_title": ("Trips you've planned", "Planladığın geziler"),
    "trips_text": ("Saved to your account, on any device.", "Hesabına kayıtlı, her cihazdan görebilirsin."),
    "trips_empty": ("You haven't planned a trip yet.", "Henüz gezi planlamadın."),
    "trips_failed": ("Could not load your trips.", "Gezilerin yüklenemedi."),
    "trip_line": (
        "From {origin} · {days} days · {travelers} · {budget} · {style}",
        "{origin} çıkışlı · {days} gün · {travelers} · {budget} · {style}",
    ),
    "trip_open": ("Open and edit", "Aç ve düzenle"),
    "trip_delete": ("Delete", "Sil"),
    "trip_delete_ask": ("Delete the {place} trip? This can't be undone.", "{place} gezisi silinsin mi? Geri alınamaz."),
    "trip_delete_confirm": ("Yes, delete", "Evet, sil"),
    "trip_deleted": ("Trip deleted", "Gezi silindi"),
    "trip_delete_failed": ("Could not delete the trip.", "Gezi silinemedi."),
    # Destinations
    "dest_title": ("Destinations", "Yerler"),
    "dest_text": (
        "Places people have planned trips to here. Pick one to see posts or add your own.",
        "Burada gezi planlanan yerler. Paylaşımları görmek ya da eklemek için birini seç.",
    ),
    "dest_empty": ("No destinations yet. Plan a trip to add the first one.", "Henüz yer yok. İlkini eklemek için gezi planla."),
    "dest_failed": ("Could not load destinations.", "Yerler yüklenemedi."),
    "dest_count": ("{count} planned", "{count} plan"),
    "dest_back": ("← All destinations", "← Tüm yerler"),
    "journal_text": (
        "Photos and notes from people who planned a trip here with this app.",
        "Bu uygulamayla buraya gezi planlamış kişilerin fotoğrafları ve notları.",
    ),
    "journal_section": ("Posts", "Paylaşımlar"),
    "journal_empty": ("No posts yet for this destination.", "Bu yer için henüz paylaşım yok."),
    "journal_failed": ("Could not load posts.", "Paylaşımlar yüklenemedi."),
    "journal_badge": ("· ✓ planned this trip", "· ✓ bu geziyi planladı"),
    "share_title": ("Share something about this trip", "Bu geziyle ilgili bir şey paylaş"),
    "share_text": (
        "A photo, a few lines, or both. Others looking at {place} will see it with your name.",
        "Fotoğraf, birkaç satır ya da ikisi. {place} sayfasına bakanlar adınla birlikte görür.",
    ),
    "share_story": ("Your note", "Notun"),
    "share_photo": ("A photo (optional)", "Fotoğraf (isteğe bağlı)"),
    "share_button": ("Share", "Paylaş"),
    "share_empty": ("Add a photo, some text, or both before sharing.", "Paylaşmadan önce fotoğraf ya da yazı ekle."),
    "share_large": ("That photo is too large. Keep it under 5 MB.", "Fotoğraf çok büyük, 5 MB'ın altında olmalı."),
    "share_done": ("Shared", "Paylaşıldı"),
    "share_failed": ("Could not share.", "Paylaşılamadı."),
    "share_locked": (
        "Plan a trip to {place} with this app to post here.",
        "Burada paylaşım yapmak için bu uygulamayla {place} gezisi planla.",
    ),
    "a_traveler": ("A traveler", "Bir gezgin"),
}

OPTIONS_TR = {
    "Budget": "Ekonomik", "Balanced": "Dengeli", "Luxury": "Lüks",
    "Food": "Yemek", "Culture": "Kültür", "Shopping": "Alışveriş", "Nature": "Doğa",
    "History": "Tarih", "Adventure": "Macera", "Nightlife": "Gece hayatı", "Art": "Sanat",
}
MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "tr": "Oca Şub Mar Nis May Haz Tem Ağu Eyl Eki Kas Ara".split(),
}


FULL_MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(),
}
# "In April" is one word in Turkish and its ending follows the month's sound.
IN_MONTH_TR = ("Ocakta Şubatta Martta Nisanda Mayısta Haziranda Temmuzda Ağustosta Eylülde "
               "Ekimde Kasımda Aralıkta").split()
WEEKDAYS = {
    "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
    "tr": "Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar".split(),
}


def translate(language: str, key: str, **values) -> str:
    text = STRINGS[key][LANGUAGES.index(language)]
    return text.format(**values) if values else text


def option_label(language: str, option: str) -> str:
    return OPTIONS_TR.get(option, option) if language == "tr" else option


def format_date(language: str, date: datetime.date) -> str:
    return f"{date.day} {MONTHS[language][date.month - 1]} {date.year}"


def format_day(language: str, date: datetime.date) -> str:
    weekday, month = WEEKDAYS[language][date.weekday()], FULL_MONTHS[language][date.month - 1]
    return f"{date.day} {month} {weekday}" if language == "tr" else f"{weekday}, {date.day} {month}"


def format_range(language: str, start: datetime.date, end: datetime.date) -> str:
    """14–18 April 2027, or both dates in full when the month changes."""
    months = FULL_MONTHS[language]
    if (start.year, start.month) != (end.year, end.month):
        return f"{format_date(language, start)} – {format_date(language, end)}"
    days = str(start.day) if start == end else f"{start.day}–{end.day}"
    return f"{days} {months[start.month - 1]} {start.year}"


def in_month(language: str, month: int) -> str:
    return IN_MONTH_TR[month - 1] if language == "tr" else FULL_MONTHS["en"][month - 1]
