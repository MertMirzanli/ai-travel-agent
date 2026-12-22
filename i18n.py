"""Interface texts in English and Turkish: key -> (en, tr)."""
import datetime

LANGUAGES = ("en", "tr")

STRINGS: dict[str, tuple[str, str]] = {
    # Navigation and account
    "nav_plan": ("✈️ Plan a trip", "✈️ Gezi planla"),
    "nav_trips": ("📖 My trips", "📖 Gezilerim"),
    "nav_destinations": ("🌍 Destinations", "🌍 Yerler"),
    "switch_language": ("🌐 Türkçe", "🌐 English"),
    "sign_in": ("Sign in", "Giriş yap"),
    "sign_in_google": ("Sign in with Google", "Google ile giriş yap"),
    "sign_out": ("Sign out", "Çıkış yap"),
    "account": ("Account", "Hesap"),
    "wall_title": ("Sign in to continue", "Devam etmek için giriş yap"),
    "wall_text": (
        "Your trips are saved to your account, and only people who planned a trip to a place can post about it.",
        "Gezilerin hesabına kaydedilir. Bir yer hakkında sadece oraya gezi planlamış kişiler paylaşım yapabilir.",
    ),
    # Home
    "home_eyebrow": ("✈️ AI Travel Planning Agent", "✈️ Yapay zekâ seyahat planlayıcı"),
    "home_title": ("A full trip, planned <em>while the kettle boils.</em>", "Çay demlenene kadar <em>gezi planın hazır.</em>"),
    "home_text": (
        "Tell it where you're flying from, where you're headed, and what you care about. It writes the "
        "itinerary, estimates the budget, and opens flight and hotel searches for you to book yourself.",
        "Nereden nereye gideceğini ve nelerden hoşlandığını yaz. Gün gün planı ve tahmini bütçeyi çıkarır, "
        "uçuş ve otel aramalarını açar. Rezervasyonu sen yaparsın.",
    ),
    "home_meta_budget": ("budget categories costed", "bütçe kalemi"),
    "home_meta_sources": ("booking searches", "rezervasyon araması"),
    "home_meta_time_value": ("&lt;1 min", "&lt;1 dk"),
    "home_meta_time": ("to a full itinerary", "planın hazırlanma süresi"),
    "sample_place": ("Lisbon, Portugal", "Lizbon, Portekiz"),
    "sample_route": ("Example · Istanbul → Lisbon · 5 nights", "Örnek · İstanbul → Lizbon · 5 gece"),
    "sample_pill": ("Within budget", "Bütçeye uygun"),
    "transport": ("Transport", "Ulaşım"),
    "accommodation": ("Accommodation", "Konaklama"),
    "food": ("Food", "Yemek"),
    "attractions_other": ("Attractions and other", "Gezilecek yerler ve diğer"),
    "sample_remaining": ("Remaining of €600", "600 €'dan kalan"),
    "flights": ("✈️ Flights", "✈️ Uçuşlar"),
    "hotels": ("🏨 Hotels", "🏨 Oteller"),
    "start": ("Start planning →", "Planlamaya başla →"),
    "how_eyebrow": ("How it works", "Nasıl çalışıyor"),
    "how_title": ("Three steps, one agent", "Üç adım"),
    "how_1_title": ("Tell it the trip", "Geziyi anlat"),
    "how_1_text": (
        "Route, dates, number of travelers, budget and what you want to do.",
        "Rota, tarih, kişi sayısı, bütçe ve ne yapmak istediğin.",
    ),
    "how_2_title": ("It plans and estimates", "Planı ve tahmini bütçeyi çıkarır"),
    "how_2_text": (
        "A day-by-day itinerary, a map, and an estimated budget in five categories.",
        "Gün gün plan, harita ve beş kalemde tahmini bütçe.",
    ),
    "how_3_title": ("You book it yourself", "Rezervasyonu sen yaparsın"),
    "how_3_text": (
        "It opens flight and hotel searches with your dates filled in. You pay on their site.",
        "Uçuş ve otel aramaları tarihlerin girilmiş halde açılır. Ödemeyi o sitelerde yaparsın.",
    ),
    # Planner form
    "plan_eyebrow": ("Plan your trip", "Gezini planla"),
    "plan_title": ("Where to, and with what budget?", "Nereye, ne kadar bütçeyle?"),
    "back": ("← Back", "← Geri"),
    "new_trip": ("Plan a new trip", "Yeni gezi planla"),
    "route_dates": ("Route and dates", "Rota ve tarih"),
    "origin": ("✈️ Flying from", "✈️ Nereden"),
    "origin_hint": ("Istanbul, Turkey", "İstanbul, Türkiye"),
    "destination": ("📍 Destination", "📍 Nereye"),
    "destination_hint": ("Tokyo, Japan", "Tokyo, Japonya"),
    "departure": ("📅 Departure date", "📅 Gidiş tarihi"),
    "days": ("🗓️ Duration (days)", "🗓️ Süre (gün)"),
    "travelers": ("👥 Travelers", "👥 Kişi sayısı"),
    "budget_style": ("Budget and style", "Bütçe ve tarz"),
    "budget": ("💰 Total budget for everyone", "💰 Herkes için toplam bütçe"),
    "currency": ("💱 Currency", "💱 Para birimi"),
    "style": ("🎒 Travel style", "🎒 Seyahat tarzı"),
    "interests": ("Interests", "İlgi alanları"),
    "interests_label": ("❤️ What are you into?", "❤️ Nelerden hoşlanırsın?"),
    "generate": ("Generate travel plan →", "Planı oluştur →"),
    "need_destination": ("Please enter a destination.", "Nereye gideceğini yaz."),
    "need_origin": (
        "Please enter your departure city. The flight estimate depends on it.",
        "Nereden gideceğini yaz. Uçuş tahmini buna göre yapılıyor.",
    ),
    "guest_note": (
        "You can plan without signing in, but the plan won't be saved. Sign in first to keep it in My trips.",
        "Giriş yapmadan plan oluşturabilirsin ama kaydedilmez. Gezilerim'de kalsın istersen önce giriş yap.",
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
    "step_locate_places": ("Finding the sights on the map", "Gezilecek yerleri haritada buluyor"),
    "step_calculate_travel_budget": ("Adding up the budget", "Bütçeyi topluyor"),
    "step_retry": ("Gemini didn't respond, trying again ({detail}/3)", "Gemini yanıt vermedi, tekrar deniyor ({detail}/3)"),
    "plan_failed": ("Could not create the plan: {error}", "Plan oluşturulamadı: {error}"),
    "plan_failed_hint": (
        "Wait a minute and try again. If it keeps failing, the Gemini quota may be used up.",
        "Bir dakika bekleyip tekrar dene. Devam ederse Gemini kotası dolmuş olabilir.",
    ),
    "refine_failed": ("Could not update the plan: {error}", "Plan güncellenemedi: {error}"),
    # Plan
    "saved": ("Saved to My trips", "Gezilerim'e kaydedildi"),
    "not_saved": (
        "The plan is ready but could not be saved to My trips. Download it to keep it.",
        "Plan hazır ama Gezilerim'e kaydedilemedi. Kaybetmemek için indir.",
    ),
    "guest_not_saved": (
        "This plan is not saved, and signing in now will clear it. Download the PDF to keep it.",
        "Bu plan kaydedilmedi, şimdi giriş yaparsan silinir. Kaybetmemek için PDF'i indir.",
    ),
    "route": ("Route", "Rota"),
    "dates": ("Dates", "Tarih"),
    "duration": ("Duration", "Süre"),
    "duration_value": ("{days} days, {nights} nights", "{days} gün, {nights} gece"),
    "travelers_short": ("Travelers", "Kişi"),
    "budget_short": ("Budget", "Bütçe"),
    "memory_note": ("🧠 Took your earlier trips into account: {places}", "🧠 Önceki gezilerini de dikkate aldı: {places}"),
    "map_title": ("Map", "Harita"),
    "map_note": (
        "Numbers are days. Only sights with a location on Wikipedia are shown.",
        "Numaralar günleri gösterir. Sadece Wikipedia'da konumu olan yerler var.",
    ),
    "days_title": ("Day by day", "Gün gün"),
    "estimate_note": (
        "**Estimated prices.** The AI guessed these costs. Check real prices before you book.",
        "**Fiyatlar tahminidir.** Bu tutarları yapay zekâ tahmin etti. Rezervasyondan önce gerçek fiyatlara bak.",
    ),
    "download_pdf": ("⬇️ Download PDF", "⬇️ PDF indir"),
    "refine_title": ("💬 Change this plan", "💬 Planı değiştir"),
    "refine_note": ("Write what you want changed. The rest stays the same.", "Neyin değişmesini istediğini yaz. Gerisi aynı kalır."),
    "refine_hint": ('e.g. "Make day 2 more relaxed"', 'örn. "2. günü daha sakin yap"'),
    "refine_button": ("Update the plan", "Planı güncelle"),
    "refine_empty": ("Type what you'd like to change first.", "Önce neyi değiştirmek istediğini yaz."),
    "trace_title": ("🧩 Agent trace", "🧩 Agent kaydı"),
    "trace_note": ("Every model and tool call behind this plan, in order.", "Bu plan için yapılan model ve araç çağrıları, sırasıyla."),
    "book_title": ("🧳 Book your trip", "🧳 Rezervasyon"),
    "book_note": (
        "These open searches on Google Flights and Booking.com. This app does not book or charge anything.",
        "Google Flights ve Booking.com aramalarını açar. Bu uygulama rezervasyon yapmaz, ödeme almaz.",
    ),
    "book_flights": ("✈️ Search on Google Flights", "✈️ Google Flights'ta ara"),
    "book_hotels": ("🏨 Search on Booking.com", "🏨 Booking.com'da ara"),
    "see_memories": ("See posts about {place} →", "{place} paylaşımlarını gör →"),
    # My trips
    "trips_eyebrow": ("Your trips", "Gezilerin"),
    "trips_title": ("Trips you've planned", "Planladığın geziler"),
    "trips_text": ("Saved to your account, on any device.", "Hesabına kayıtlı, her cihazdan görebilirsin."),
    "trips_empty": ("You haven't planned a trip yet.", "Henüz gezi planlamadın."),
    "trips_failed": ("Could not load your trips: {error}", "Gezilerin yüklenemedi: {error}"),
    "trip_line": (
        "From {origin} · {days} days · {travelers} travelers · {budget} · {style}",
        "{origin} çıkışlı · {days} gün · {travelers} kişi · {budget} · {style}",
    ),
    "trip_open": ("Open and edit", "Aç ve düzenle"),
    "trip_delete": ("Delete", "Sil"),
    "trip_delete_ask": ("Delete the {place} trip? This can't be undone.", "{place} gezisi silinsin mi? Geri alınamaz."),
    "trip_delete_confirm": ("Yes, delete", "Evet, sil"),
    "trip_deleted": ("Trip deleted", "Gezi silindi"),
    "trip_delete_failed": ("Could not delete the trip: {error}", "Gezi silinemedi: {error}"),
    # Destinations
    "dest_eyebrow": ("Community", "Topluluk"),
    "dest_title": ("Destinations", "Yerler"),
    "dest_text": (
        "Places people have planned trips to here. Pick one to see posts or add your own.",
        "Burada gezi planlanan yerler. Paylaşımları görmek ya da eklemek için birini seç.",
    ),
    "dest_empty": ("No destinations yet. Plan a trip to add the first one.", "Henüz yer yok. İlkini eklemek için gezi planla."),
    "dest_failed": ("Could not load destinations: {error}", "Yerler yüklenemedi: {error}"),
    "dest_count": ("{count} planned", "{count} plan"),
    "dest_open": ("Open {place}", "{place} sayfasını aç"),
    "dest_back": ("← All destinations", "← Tüm yerler"),
    "journal_eyebrow": ("Destination journal", "Yer günlüğü"),
    "journal_text": (
        "Photos and notes from people who planned a trip here with this app.",
        "Bu uygulamayla buraya gezi planlamış kişilerin fotoğrafları ve notları.",
    ),
    "journal_section": ("📖 Posts", "📖 Paylaşımlar"),
    "journal_empty": ("No posts yet for this destination.", "Bu yer için henüz paylaşım yok."),
    "journal_failed": ("Could not load posts: {error}", "Paylaşımlar yüklenemedi: {error}"),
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
    "share_failed": ("Could not share: {error}", "Paylaşılamadı: {error}"),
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


def translate(language: str, key: str, **values) -> str:
    text = STRINGS[key][LANGUAGES.index(language)]
    return text.format(**values) if values else text


def option_label(language: str, option: str) -> str:
    return OPTIONS_TR.get(option, option) if language == "tr" else option


def format_date(language: str, date: datetime.date) -> str:
    return f"{date.day} {MONTHS[language][date.month - 1]} {date.year}"
