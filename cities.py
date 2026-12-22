"""City suggestions for the From and To fields.

One line per country: English name = Turkish name: cities. A city is written
as English = Turkish = other spellings; one name is enough if they are the same.
"!" marks names shared by well-known places elsewhere, which are filled in with
their country. Any other place can still be typed by hand."""

_COUNTRIES = """
Türkiye: Istanbul=İstanbul, Ankara, Izmir=İzmir, Antalya, Cappadocia=Kapadokya, Bodrum, Fethiye, Marmaris, Trabzon, Bursa, Gaziantep, Konya, Adana, Mersin, Eskişehir, Çanakkale, Mardin, Şanlıurfa=Şanlıurfa=Urfa, Diyarbakır, Van, Kars, Erzurum, Rize, Samsun, Kayseri, Nevşehir, Göreme, Denizli, Pamukkale, Muğla, Kuşadası, Alanya, Side, Kemer, Belek, Kaş, Kalkan, Datça, Dalyan, Ölüdeniz, Çeşme, Alaçatı, Ayvalık, Bozcaada, Gökçeada, Assos, Şile, Ağva, Abant, Uludağ, Safranbolu, Amasra, Hatay=Hatay=Antakya, Adıyaman, Afyonkarahisar=Afyonkarahisar=Afyon, Ağrı, Aksaray, Amasya, Ardahan, Artvin, Aydın, Balıkesir, Bartın, Batman, Bayburt, Bilecik, Bingöl, Bitlis, Bolu, Burdur, Çankırı, Çorum, Düzce, Edirne, Elazığ, Erzincan, Giresun, Gümüşhane, Hakkari, Iğdır, Isparta, Kahramanmaraş=Kahramanmaraş=Maraş, Karabük, Karaman, Kastamonu, Kilis, Kırıkkale, Kırklareli, Kırşehir, Kocaeli=Kocaeli=İzmit, Kütahya, Malatya, Manisa, Muş, Niğde, Ordu, Osmaniye, Sakarya=Sakarya=Adapazarı, Siirt, Sinop, Sivas, Şırnak, Tekirdağ, Tokat, Tunceli=Tunceli=Dersim, Uşak, Yalova, Yozgat, Zonguldak
Northern Cyprus=Kuzey Kıbrıs: Kyrenia=Girne, Famagusta=Gazimağusa=Mağusa, Nicosia=Lefkoşa
Italy=İtalya: Rome=Roma, Milan=Milano, Venice=Venedik=Venezia, Florence=Floransa=Firenze, Naples=Napoli, Turin=Torino, Bologna, Verona, Pisa, Genoa=Cenova=Genova, Palermo, Catania=Katanya, Bari, Siena, Sorrento, Amalfi, Como, Sardinia=Sardinya, Sicily=Sicilya
Spain=İspanya: Barcelona=Barselona, Madrid, Seville=Sevilla, !Valencia=Valensiya, !Granada, Malaga=Malaga=Málaga, Bilbao, San Sebastian, !Cordoba=Kurtuba=Córdoba, Toledo, Ibiza=İbiza, Mallorca=Mallorca=Majorca=Palma, Tenerife, Gran Canaria, Santiago de Compostela
France=Fransa: Paris, Nice=Nis, Lyon, Marseille=Marsilya, Bordeaux, Strasbourg=Strazburg, Toulouse, Cannes, Lille, Colmar, Avignon, Annecy, Montpellier, Nantes, Corsica=Korsika
United Kingdom=Birleşik Krallık: London=Londra, Edinburgh, Manchester, Liverpool, !Birmingham, Glasgow, Oxford, !Cambridge, Bristol, Bath, York, Brighton, Leeds, Belfast, Cardiff
Germany=Almanya: Berlin, Munich=Münih=München, Hamburg, Frankfurt, Cologne=Köln, Düsseldorf, Stuttgart, Dresden, Nuremberg=Nürnberg, Leipzig, Hanover=Hannover, Bremen, Heidelberg, Bonn, Dortmund
Netherlands=Hollanda: Amsterdam, Rotterdam, The Hague=Lahey=Den Haag, Utrecht, Eindhoven, Maastricht
Belgium=Belçika: Brussels=Brüksel, Bruges=Brugge, Ghent=Gent, Antwerp=Anvers=Antwerpen
Luxembourg=Lüksemburg: Luxembourg=Lüksemburg
Switzerland=İsviçre: Zurich=Zürih=Zürich, Geneva=Cenevre=Genève, Basel, Bern, Lucerne=Luzern, Interlaken, Lausanne=Lozan, Zermatt
Austria=Avusturya: Vienna=Viyana=Wien, Salzburg, Innsbruck, Hallstatt, Graz
Czechia=Çekya: Prague=Prag=Praha, Brno, Cesky Krumlov=Cesky Krumlov=Český Krumlov, Karlovy Vary
Hungary=Macaristan: Budapest=Budapeşte
Poland=Polonya: Warsaw=Varşova=Warszawa, Krakow=Krakov=Kraków, Gdansk=Gdansk=Gdańsk, Wroclaw=Wroclaw=Wrocław, Poznan=Poznan=Poznań
Slovakia=Slovakya: Bratislava
Slovenia=Slovenya: Ljubljana, Bled
Croatia=Hırvatistan: Zagreb, Dubrovnik, Split, Zadar, Pula
Bosnia and Herzegovina=Bosna-Hersek: Sarajevo=Saraybosna, Mostar
Serbia=Sırbistan: Belgrade=Belgrad=Beograd, Novi Sad, Nis=Niş
Montenegro=Karadağ: Budva, Kotor, Podgorica=Podgoritsa
North Macedonia=Kuzey Makedonya: Skopje=Üsküp, Ohrid=Ohri
Kosovo=Kosova: Pristina=Priştine, Prizren
Albania=Arnavutluk: Tirana=Tiran, Saranda=Saranda=Sarandë, Ksamil
Greece=Yunanistan: Athens=Atina, Thessaloniki=Selanik, Santorini, Mykonos=Mikonos, Rhodes=Rodos, Crete=Girit, Kos=İstanköy=Kos, Lesbos=Midilli, Chios=Sakız Adası=Sakız, Samos=Sisam, Corfu=Korfu, Kavala, Alexandroupoli=Dedeağaç, Heraklion=Kandiye, Meteora
Cyprus=Kıbrıs: Larnaca=Larnaka, Limassol, Paphos=Baf
Bulgaria=Bulgaristan: Sofia=Sofya, Plovdiv=Filibe=Plovdiv, Varna, Burgas, Bansko
Romania=Romanya: Bucharest=Bükreş, Brasov=Braşov, Cluj-Napoca, Sibiu, Constanta=Köstence
Moldova: Chisinau=Kişinev
Ukraine=Ukrayna: Kyiv=Kiev, Lviv, Odesa=Odessa
Russia=Rusya: Moscow=Moskova, Saint Petersburg=St. Petersburg=Petersburg, Kazan, Sochi=Soçi, Murmansk
Portugal=Portekiz: Lisbon=Lizbon=Lisboa, Porto, Faro, Madeira, Sintra
Ireland=İrlanda: Dublin, Galway, Cork
Iceland=İzlanda: Reykjavik=Reykjavik=Reykjavík
Norway=Norveç: Oslo, Bergen, Tromsø, Trondheim, Stavanger
Sweden=İsveç: Stockholm=Stokholm, Gothenburg=Göteborg, Malmö, Kiruna
Denmark=Danimarka: Copenhagen=Kopenhag=København, Aarhus, Billund
Finland=Finlandiya: Helsinki, Rovaniemi, Tampere, Turku
Estonia=Estonya: Tallinn=Tallin
Latvia=Letonya: Riga
Lithuania=Litvanya: Vilnius, Kaunas
Malta: Valletta=Valetta
Monaco=Monako: Monaco=Monako
Georgia=Gürcistan: Tbilisi=Tiflis, Batumi=Batum
Azerbaijan=Azerbaycan: Baku=Bakü, Ganja=Gence, Sheki=Şeki
Armenia=Ermenistan: Yerevan=Erivan
Japan=Japonya: Tokyo, Osaka, Kyoto, Hiroshima=Hiroşima, Nara, Sapporo, Fukuoka, Okinawa, Nagoya, Yokohama
South Korea=Güney Kore: Seoul=Seul, Busan, Jeju=Jeju=Jeju Island
China=Çin: Beijing=Pekin, Shanghai=Şanghay, Guangzhou, Shenzhen=Şenzen=Shenzhen, Chengdu, Xi'an=Şian=Xian, Hangzhou, Guilin
Hong Kong: Hong Kong
Macau=Makao: Macau=Makao
Taiwan=Tayvan: Taipei
Thailand=Tayland: Bangkok, Phuket, Chiang Mai, Krabi, Pattaya, Koh Samui
Vietnam: Hanoi, Ho Chi Minh City=Ho Chi Minh=Saigon, Da Nang, Hoi An, Ha Long Bay=Ha Long Körfezi
Cambodia=Kamboçya: Siem Reap, Phnom Penh
Laos: Luang Prabang, Vientiane
Singapore=Singapur: Singapore=Singapur
Malaysia=Malezya: Kuala Lumpur, Langkawi, Penang
Indonesia=Endonezya: Bali, Jakarta=Cakarta, Yogyakarta, Lombok
Philippines=Filipinler: Manila, Cebu, Boracay, Palawan
India=Hindistan: Delhi=Delhi=New Delhi=Yeni Delhi, Mumbai=Mumbai=Bombay, Jaipur, Agra, Goa, Bangalore=Bangalore=Bengaluru, Kolkata=Kalküta, Chennai, Varanasi
Nepal: Kathmandu=Katmandu, Pokhara
Sri Lanka: Colombo=Kolombo, Kandy, Ella
Maldives=Maldivler: Maldives=Maldivler=Male
Pakistan: Islamabad=İslamabad, Lahore=Lahor, Karachi=Karaçi
Uzbekistan=Özbekistan: Tashkent=Taşkent, Samarkand=Semerkant, Bukhara=Buhara, Khiva=Hive
Kazakhstan=Kazakistan: Almaty=Almatı, Astana
Kyrgyzstan=Kırgızistan: Bishkek=Bişkek
Turkmenistan=Türkmenistan: Ashgabat=Aşkabat
Mongolia=Moğolistan: Ulaanbaatar=Ulan Batur
Iran=İran: Tehran=Tahran, Isfahan=İsfahan, Shiraz=Şiraz, Tabriz=Tebriz
United Arab Emirates=Birleşik Arap Emirlikleri: Dubai, Abu Dhabi=Abu Dabi, Sharjah=Şarika
Qatar=Katar: Doha
Saudi Arabia=Suudi Arabistan: Mecca=Mekke, Medina=Medine, Riyadh=Riyad, Jeddah=Cidde, AlUla
Kuwait=Kuveyt: Kuwait City=Kuveyt=Kuwait
Bahrain=Bahreyn: Manama
Oman=Umman: Muscat=Maskat
Jordan=Ürdün: Amman, Petra, Aqaba=Akabe
Lebanon=Lübnan: Beirut=Beyrut
Israel=İsrail: Tel Aviv
Jerusalem=Kudüs: Jerusalem=Kudüs
Iraq=Irak: Baghdad=Bağdat, Erbil
Egypt=Mısır: Cairo=Kahire, Sharm El Sheikh=Şarm El-Şeyh=Sharm, Hurghada, Luxor=Luksor, Aswan=Asvan, !Alexandria=İskenderiye
Morocco=Fas: Marrakesh=Marakeş=Marrakech, Casablanca=Kazablanka, Fez=Fes, Tangier=Tanca, Chefchaouen=Şafşavan, Rabat
Tunisia=Tunus: Tunis=Tunus, Hammamet, Djerba=Cerbe, Sousse=Suse
Algeria=Cezayir: Algiers=Cezayir, Oran
South Africa=Güney Afrika: Cape Town, Johannesburg, Durban
Kenya: Nairobi, Mombasa
Tanzania=Tanzanya: Zanzibar, Dar es Salaam=Darüsselam, Arusha
Ethiopia=Etiyopya: Addis Ababa=Addis Ababa=Adis Ababa
Senegal: Dakar
Nigeria=Nijerya: Lagos, Abuja
Ghana=Gana: Accra=Akra
Rwanda=Ruanda: Kigali
Mauritius: Mauritius=Mauritius=Port Louis
Seychelles=Seyşeller: Seychelles=Seyşeller=Mahe
Madagascar=Madagaskar: Antananarivo
Namibia=Namibya: Windhoek
United States=ABD: New York=New York=NYC, Los Angeles, San Francisco, Miami, Las Vegas, Chicago=Şikago=Chicago, Washington=Washington=Washington DC, Boston, Orlando, Seattle, San Diego, Honolulu=Honolulu=Hawaii, New Orleans, Philadelphia=Philadelphia=Filadelfiya, Houston, Dallas, Austin, Denver, Atlanta, Nashville, Portland, Phoenix
Canada=Kanada: Toronto, Vancouver, Montreal=Montreal=Montréal, Quebec City=Quebec=Québec, Ottawa, Calgary, Banff
Mexico=Meksika: Mexico City=Meksiko=Ciudad de Mexico, Cancun=Cancun=Cancún, Tulum, Playa del Carmen, Oaxaca
Cuba=Küba: Havana, Varadero, Trinidad
Dominican Republic=Dominik Cumhuriyeti: Punta Cana, Santo Domingo
Costa Rica=Kosta Rika: !San Jose=San Jose=San José
Panama: Panama City=Panama
Brazil=Brezilya: Rio de Janeiro, Sao Paulo=Sao Paulo=São Paulo, Salvador, Florianopolis=Florianopolis=Florianópolis, Foz do Iguacu=Foz do Iguacu=Iguazu=Iguaçu
Argentina=Arjantin: Buenos Aires, Mendoza, Bariloche, Ushuaia
Chile=Şili: !Santiago, Valparaiso=Valparaiso=Valparaíso, San Pedro de Atacama
Peru: Lima, Cusco=Cusco=Cuzko=Cuzco, Machu Picchu
Colombia=Kolombiya: Bogota=Bogota=Bogotá, Medellin=Medellin=Medellín, Cartagena
Ecuador=Ekvador: Quito=Kito, Galapagos
Bolivia=Bolivya: La Paz, Uyuni
Uruguay: Montevideo
Australia=Avustralya: Sydney=Sidney, Melbourne, Brisbane, !Perth, Adelaide, Gold Coast, Cairns
New Zealand=Yeni Zelanda: Auckland, Queenstown, Wellington, Christchurch
Fiji: Nadi=Nadi=Fiji
French Polynesia=Fransız Polinezyası: Bora Bora, Tahiti
"""

# What the panel shows before anything is typed: heading (en, tr) and cities by English name.
_GROUPS = [
    ("Popular", "Popüler", "Istanbul, Paris, Rome, London, Tokyo, New York"),
    ("Türkiye", "Türkiye", "Antalya, Izmir, Cappadocia, Bodrum, Trabzon, Mardin"),
    ("Europe", "Avrupa", "Barcelona, Amsterdam, Prague, Vienna, Budapest, Athens"),
    ("Asia", "Asya", "Bangkok, Bali, Seoul, Singapore, Baku, Tbilisi"),
    ("Middle East and Africa", "Orta Doğu ve Afrika", "Dubai, Cairo, Marrakesh, Doha, Cape Town, Zanzibar"),
    ("Americas", "Amerika", "Los Angeles, Miami, Toronto, Mexico City, Rio de Janeiro, Buenos Aires"),
]


def _names(text: str) -> list[str]:
    names = [name.strip() for name in text.split("=")]
    return names if len(names) > 1 else names * 2


def city_suggestions(language: str) -> dict:
    """The city list and the opening groups in one language, for city_picker.js."""
    column = 1 if language == "tr" else 0
    cities, by_english_name = [], {}
    for line in _COUNTRIES.strip().splitlines():
        country_text, _, city_text = line.partition(": ")
        country = _names(country_text)
        for text in city_text.split(", "):
            names = _names(text.lstrip("!"))
            value = f"{names[column]}, {country[column]}" if text.startswith("!") else names[column]
            city = {"name": names[column], "country": country[column], "value": value, "also": [*names, *country]}
            cities.append(city)
            by_english_name.setdefault(names[0], city)
    groups = [
        {"title": group[column], "cities": [by_english_name[name] for name in group[2].split(", ")]}
        for group in _GROUPS
    ]
    return {"cities": cities, "groups": groups}
