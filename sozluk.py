"""Mercek AI yatırım sözlüğü: "ters repo nedir", "para piyasası fonu nedir" gibi sorulara kısa, kaynaktan bağımsız
genel bilgi. Tanımlar ders kitabı düzeyindedir; oran ve tutar gibi sık değişen bilgiler bilerek verilmez.
Al/sat önerisi içermez.
"""
import fon_profili

TR_MAP = str.maketrans("İIŞĞÜÖÇÂÎÛ", "iışğüöçâîû")


def norm(s):
    return (s or "").translate(TR_MAP).lower().replace("â", "a").replace("î", "i").replace("û", "u")


# (başlık, [aranacak ifadeler], açıklama)
TERIMLER = [
 ("Enflasyon ve reel getiri", ["enflasyon", "reel getiri", "alım gücü", "alim gucu"],
  "Enflasyon, fiyatların genel düzeyinin artmasıdır; paranın alım gücünü azaltır. Bir yatırımın gerçek (reel) kazancı, "
  "getirisinden enflasyonun etkisi düşülerek bulunur: fonun %30 kazandırdığı bir yılda enflasyon %40 ise paran nominal "
  "olarak artmış ama alım gücün azalmıştır. Bu yüzden getiriler her zaman aynı dönemin enflasyonuyla birlikte değerlendirilmelidir."),
 ("Çeşitlendirme", ["çeşitlendirme", "cesitlendirme", "diversifikasyon", "riski dağıt"],
  "Çeşitlendirme, birikimi farklı etkenlere bağlı varlıklara (ör. hisse, tahvil, altın, para piyasası) dağıtarak tek bir "
  "varlıktaki düşüşün etkisini azaltmaktır. Aynı türdeki fonlar genellikle birlikte hareket ettiği için yalnızca fon sayısını "
  "artırmak yetmez; türlerin farklı olması önemlidir. Çeşitlendirme riski azaltır ama tamamen ortadan kaldırmaz."),
 ("Valör (T+n)", ["t+n", "t + n", "t+0", "t+1", "t+2", "t+3", "t+4", "t+5", "valör", "valor"],
  "Valör, fon emrinin hangi günün fiyatından gerçekleşeceğini ve paranın ne zaman hesaba geçeceğini gösterir. "
  "T işlem (emir) günüdür, n ise kaç iş günü sonra olduğudur. T+0: emir aynı gün açıklanan fiyattan gerçekleşir "
  "(çoğu para piyasası fonunda alım). T+1: bir iş günü sonraki fiyattan gerçekleşir. T+2: satışta para iki iş günü sonra "
  "hesaba geçer (birçok hisse senedi fonunda). Yabancı varlık içeren fonlarda valör daha uzun olabilir. Hafta sonu ve "
  "resmî tatiller iş günü sayılmaz. Bir fonun kesin valörü izahnamesinde ve TEFAS'taki fon sayfasında yazar; MERCEK'te "
  "her fonun yanında \"T+n\" olarak gösterilir."),
 ("Ters repo", ["ters repo", "ters-repo"],
  "Ters repo, bir yatırımcının bir menkul kıymeti (genellikle devlet tahvili) belirli bir tarihte belirli bir fiyattan geri "
  "satma sözüyle satın almasıdır. Ekonomik olarak teminatlı, çok kısa vadeli borç vermek gibidir: para veren taraf faiz "
  "kazanır, karşılığında elinde teminat olarak menkul kıymet tutar. Para piyasası fonları boştaki nakdi çoğunlukla gecelik "
  "ya da birkaç günlük ters repoda değerlendirir. Getirisi kısa vadeli faizlere bağlıdır; teminatlı olduğu için riski düşüktür."),
 ("Repo", ["repo"],
  "Repo, elindeki menkul kıymeti belirli bir tarihte geri almak üzere satarak kısa vadeli borçlanmaktır. Aynı işlem karşı "
  "taraf için ters repodur. Türkiye'de Merkez Bankası'nın politika faizi, bir hafta vadeli repo ihalelerinde uygulanan faiz "
  "oranıdır."),
 ("Politika faizi", ["politika faizi", "faiz kararı", "faiz karari", "merkez bankası faiz", "merkez bankasi faiz"],
  "Politika faizi, Türkiye Cumhuriyet Merkez Bankası'nın (TCMB) para politikasındaki ana faiz oranıdır ve Para Politikası "
  "Kurulu (PPK) toplantılarında belirlenir. Yükseldiğinde mevduat ve para piyasası fonu getirileri genellikle artar, mevcut "
  "tahvillerin fiyatı düşer; düştüğünde tersi olur. Hisse fonları da faiz kararlarından etkilenebilir."),
 ("PPK", ["ppk", "para politikası kurulu"],
  "PPK (Para Politikası Kurulu), TCMB'de politika faizine karar veren kuruldur. Toplantı takvimi yıl başında açıklanır ve "
  "kararlar aynı gün TCMB'nin internet sitesinde yayımlanır."),
 ("TCMB", ["tcmb", "merkez bankası", "merkez bankasi"],
  "Türkiye Cumhuriyet Merkez Bankası; fiyat istikrarını sağlamakla görevlidir, politika faizini belirler, döviz rezervlerini "
  "yönetir ve finansal sistemle ilgili veriler (ör. Finansal İstikrar Raporu) yayımlar."),
 ("Mevduat", ["mevduat"],
  "Mevduat, bankaya yatırılan paradır. Vadeli mevduatta faiz oranı baştan bellidir; vade bozulursa faiz kaybedilebilir. "
  "Belirli bir tutara kadar TMSF sigortası kapsamındadır. Yatırım fonları ise mevduat sigortası kapsamında değildir; "
  "getirileri her gün açıklanan fiyata göre değişir."),
 ("Faiz", ["faiz nedir", "faiz ne demek", "faiz nasıl", "nominal faiz", "reel faiz"],
  "Faiz, paranın belirli bir süre kullanılmasının bedelidir. Nominal faiz ilan edilen orandır; reel faiz ise enflasyondan "
  "arındırılmış orandır (yaklaşık: nominal faiz − enflasyon). Reel faiz negatifse para TL olarak büyüse de satın alma gücü azalır."),
 ("Enflasyon", ["tüfe", "tufe", "üfe", "ufe"],
  "TÜFE (Tüketici Fiyat Endeksi), tüketicinin satın aldığı mal ve hizmetlerin fiyatlarındaki ortalama değişimi ölçer ve TÜİK "
  "tarafından her ay açıklanır. Yıllık TÜFE değişimi genellikle 'enflasyon' olarak anılır. Yatırım getirisini enflasyonla "
  "karşılaştırmak reel getiriyi gösterir."),
 ("Tahvil", ["tahvil"],
  "Tahvil, devletin ya da şirketlerin borçlanmak için çıkardığı, vadesi genellikle bir yıldan uzun borçlanma aracıdır. Alan kişi "
  "ihraççıya borç vermiş olur; karşılığında faiz (kupon) ve vade sonunda anaparayı alır. Faizler yükseldiğinde mevcut "
  "tahvillerin fiyatı düşer, faizler düştüğünde yükselir; buna faiz riski denir."),
 ("Bono", ["bono"],
  "Bono, vadesi bir yıl ve daha kısa olan borçlanma aracıdır. Hazine bonosu devletin, finansman bonosu şirketlerin çıkardığı "
  "bonodur. Genellikle iskontolu satılır: bugün daha düşük fiyattan alınır, vadede nominal değeri ödenir."),
 ("DİBS", ["dibs", "devlet iç borçlanma", "devlet tahvili", "hazine bonosu", "hazine tahvili"],
  "DİBS (Devlet İç Borçlanma Senetleri), Hazine ve Maliye Bakanlığı'nın TL ya da döviz cinsinden çıkardığı bono ve tahvillerdir. "
  "Devlet garantisinde olduğu için kredi riski en düşük borçlanma araçları sayılır; ama faiz ve enflasyon riski taşır."),
 ("Özel sektör tahvili", ["özel sektör tahvili", "ozel sektor tahvili", "öst", "finansman bonosu"],
  "Özel sektör borçlanma araçları, şirketlerin ve bankaların çıkardığı bono ve tahvillerdir. Devlet tahvillerine göre genellikle "
  "daha yüksek faiz verirler, çünkü şirketin borcunu ödeyememe riski (kredi riski) vardır."),
 ("Eurobond", ["eurobond"],
  "Eurobond, devletin ya da şirketlerin döviz cinsinden (genellikle dolar veya euro) ve uluslararası piyasalarda çıkardığı "
  "tahvildir. Getiri döviz cinsindendir; TL'ye çevrildiğinde kur değişimi de sonucu etkiler."),
 ("Kira sertifikası (sukuk)", ["kira sertifika", "sukuk"],
  "Kira sertifikası (sukuk), faizsiz finans ilkelerine uygun borçlanma aracıdır. Getiri faiz yerine bir varlığın kira geliri "
  "ya da ortaklık kârından sağlanır. Katılım fonları ve katılım bankaları bu araçları kullanır."),
 ("Katılım fonu", ["katılım fon", "katilim fon", "faizsiz fon", "katılım bank"],
  "Katılım fonları, yalnızca faizsiz finans ilkelerine uygun araçlara (kira sertifikası, katılım hesabı, belirli hisseler, "
  "altın) yatırım yapan fonlardır. Bir danışma kurulunun onayıyla yönetilir. Riski içerdiği araçlara göre değişir."),
 ("Kupon", ["kupon"],
  "Kupon, tahvilin sahibine dönemsel olarak ödediği faizdir (ör. altı ayda bir). Kuponsuz tahviller iskontolu satılır ve "
  "getirileri alış fiyatı ile vade sonu değeri arasındaki farktan gelir."),
 ("Vade", ["vade nedir", "vade ne demek", "vadesi ne"],
  "Vade, bir yatırımın ya da borcun sona erip anaparanın geri ödendiği tarihtir. Borçlanma araçlarında vade uzadıkça "
  "faiz değişimlerine duyarlılık, yani fiyat dalgalanması artar."),
 ("Hisse senedi", ["hisse senedi nedir", "hisse nedir", "hisse ne demek", "pay senedi"],
  "Hisse senedi (pay), bir şirketin sermayesinin bir parçasına sahip olmayı gösterir. Hissedar şirketin kârından temettü "
  "alabilir ve şirketin değeri arttıkça hisse fiyatı yükselebilir; şirket kötü giderse değer kaybedebilir. Türkiye'de hisseler "
  "Borsa İstanbul'da işlem görür."),
 ("Temettü", ["temettü", "temettu", "kâr payı", "kar payı"],
  "Temettü (kâr payı), şirketin dağıtılabilir kârının bir kısmını nakit ya da bedelsiz hisse olarak ortaklarına ödemesidir. "
  "Hisse fonlarında temettüler fonun içinde kalır ve fon fiyatına yansır; yatırımcıya ayrıca ödenmez."),
 ("Halka arz", ["halka arz"],
  "Halka arz, bir şirketin hisselerini ilk kez borsada satışa sunmasıdır. İzahname SPK onayından geçer; talep toplama "
  "sonrasında hisseler Borsa İstanbul'da işlem görmeye başlar. İlk günlerde fiyat dalgalanması yüksek olabilir."),
 ("BIST 100", ["bist 100", "bist100", "bist-100", "borsa istanbul"],
  "BIST 100, Borsa İstanbul'da işlem gören ve piyasa değeri ile işlem hacmi en yüksek 100 şirketin hisselerinden oluşan "
  "endekstir. Türkiye borsasının genel yönünü göstermek için kullanılır. Endeks fonları bu endeksi birebir takip etmeye çalışır."),
 ("Endeks", ["endeks nedir", "endeks ne demek"],
  "Endeks, bir grup varlığın fiyatlarındaki ortalama değişimi tek bir sayıyla gösteren göstergedir (ör. BIST 100, S&P 500). "
  "Endeks fonları ve borsa yatırım fonları bir endeksi taklit ederek düşük maliyetle çeşitlendirme sağlar."),
 ("F/K oranı", ["f/k", "fiyat kazanç"],
  "F/K (fiyat/kazanç) oranı, hisse fiyatının hisse başına yıllık kâra bölünmesiyle bulunur. Yatırımcının şirketin bir liralık "
  "kârı için kaç lira ödediğini gösterir. Tek başına 'ucuz' ya da 'pahalı' demez; aynı sektördeki şirketlerle karşılaştırılır."),
 ("PD/DD oranı", ["pd/dd", "piyasa değeri / defter", "defter değeri"],
  "PD/DD, şirketin piyasa değerinin özkaynaklarına (defter değerine) oranıdır. 1'in altı, şirketin borsada özkaynağından "
  "düşük değerlendiğini gösterir; ama bunun nedeni zayıf kârlılık da olabilir."),
 ("Borsa yatırım fonu (BYF)", ["borsa yatırım fonu", "borsa yatirim fonu", "byf", "etf"],
  "Borsa yatırım fonu (BYF, yabancı adıyla ETF), bir endeksi ya da varlığı (ör. altın) takip eden ve hisse senedi gibi borsada "
  "gün içinde alınıp satılabilen fondur. Klasik yatırım fonlarından farkı, fiyatının gün içinde sürekli değişmesi ve "
  "aracı kurum hesabıyla borsadan alınmasıdır."),
 ("Portföy", ["portföy nedir", "portfoy nedir", "portföy ne demek"],
  "Portföy, bir kişinin ya da fonun sahip olduğu yatırımların bütünüdür (fonlar, hisseler, mevduat, altın vb.). Portföyün "
  "riski içindeki varlıkların türüne ve birbirine göre nasıl hareket ettiğine bağlıdır."),
 ("Volatilite", ["volatilite", "oynaklık", "oynaklik"],
  "Volatilite (oynaklık), bir yatırımın fiyatının ne kadar inip çıktığını gösterir. Genellikle getirilerin standart sapmasıyla "
  "ölçülür. Yüksek volatilite, kısa vadede daha büyük kazanç ya da kayıp olasılığı demektir. SPK'nın 1–7 risk değeri de "
  "volatiliteye göre hesaplanır."),
 ("Likidite", ["likidite", "likit"],
  "Likidite, bir yatırımın değer kaybetmeden ne kadar hızlı nakde çevrilebildiğini gösterir. Para piyasası fonları ve mevduat "
  "yüksek likidittir; gayrimenkul düşük likidittir. Fonlarda nakde dönüş süresini valör belirler."),
 ("Kur riski", ["kur riski", "döviz riski", "doviz riski"],
  "Kur riski, döviz kurundaki değişimin yatırımın TL değerini etkilemesidir. Yabancı hisse, eurobond ve döviz fonları kur "
  "riski taşır: TL değer kazanırsa bu fonların TL getirisi azalabilir."),
 ("Faiz riski", ["faiz riski"],
  "Faiz riski, faiz oranlarındaki değişimin yatırımın değerini etkilemesidir. Özellikle uzun vadeli tahvil ve borçlanma araçları "
  "fonlarında, faizler yükseldiğinde fiyatlar düşer."),
 ("Kaldıraç", ["kaldıraç", "kaldirac"],
  "Kaldıraç, kendi parasından daha büyük bir pozisyon açmak için borç ya da türev araç kullanmaktır. Kazancı da kaybı da büyütür; "
  "kaldıraçlı işlemlerde yatırılan paranın tamamından fazlası kaybedilebilir. Küçük yatırımcı için yüksek risklidir."),
 ("VİOP / vadeli işlem", ["viop", "vadeli işlem", "vadeli islem", "opsiyon", "türev", "turev"],
  "VİOP (Vadeli İşlem ve Opsiyon Piyasası), Borsa İstanbul'da vadeli işlem ve opsiyon sözleşmelerinin alınıp satıldığı "
  "piyasadır. Bu türev araçlar ileri bir tarihteki fiyat üzerine yapılır ve kaldıraç içerir; riskleri yüksektir."),
 ("Açığa satış", ["açığa satış", "aciga satis"],
  "Açığa satış, sahip olunmayan bir hisseyi ödünç alıp satmak ve daha sonra daha ucuza geri alıp iade etmeyi ummaktır. "
  "Fiyat yükselirse kayıp teorik olarak sınırsızdır. SPK zaman zaman açığa satışa kısıtlama getirebilir."),
 ("Piyasa emri ve limit emir", ["piyasa emri", "limit emir", "emir türü", "emir turu"],
  "Piyasa emri, o an piyasadaki en iyi fiyattan hemen gerçekleşen emirdir. Limit emir ise belirlediğin fiyattan ya da daha iyi "
  "bir fiyattan gerçekleşir; fiyat oraya gelmezse gerçekleşmeyebilir. Yatırım fonlarında bu ayrım yoktur: fon emirleri "
  "valöre göre açıklanan fiyattan gerçekleşir."),
 ("Birim pay değeri", ["birim pay", "pay değeri", "fon fiyatı", "fon fiyati"],
  "Birim pay değeri (fon fiyatı), fonun toplam varlık değerinin, yükümlülükler düşüldükten sonra tedavüldeki pay sayısına "
  "bölünmesiyle bulunur. Her iş günü hesaplanır ve TEFAS'ta yayımlanır. Yönetim ücreti bu fiyattan günlük olarak düşülmüştür."),
 ("Fon büyüklüğü", ["fon büyüklüğü", "fon buyuklugu", "portföy büyüklüğü"],
  "Fon büyüklüğü, fonun yönettiği toplam varlık değeridir. Büyük fonlar genellikle daha likittir ama büyüklük tek başına "
  "performans ya da güvenlik göstergesi değildir. TEFAS'ta fonun yatırımcı sayısıyla birlikte görülebilir."),
 ("Yönetim ücreti", ["yönetim ücreti", "yonetim ucreti", "toplam gider", "fon gider"],
  "Yönetim ücreti, portföy yönetim şirketinin fonu yönetmek için aldığı yıllık ücrettir; fon fiyatından her gün küçük "
  "parçalar halinde düşülür. Oran fonun izahnamesinde ve KAP'ta yazar. Fonun toplam giderleri için de bir üst sınır vardır."),
 ("Portföy yönetim şirketi", ["portföy yönetim şirketi", "portfoy yonetim sirketi", "pys", "fon şirketi", "kurucu"],
  "Portföy yönetim şirketi, yatırım fonlarını kuran ve yöneten, SPK'dan izinli şirkettir. Fonun varlıkları şirketin kendi "
  "varlıklarından ayrıdır ve saklayıcı kuruluşta (ör. Takasbank, bankalar) tutulur."),
 ("Takasbank", ["takasbank", "saklayıcı", "saklayici"],
  "Takasbank (İstanbul Takas ve Saklama Bankası), sermaye piyasalarında takas ve saklama hizmeti veren kuruluştur. TEFAS'ı "
  "da Takasbank işletir. Fon varlıklarının yönetim şirketinden ayrı bir saklayıcıda tutulması yatırımcıyı korur."),
 ("KAP", ["kap nedir", "kamuyu aydınlatma", "kamuyu aydinlatma"],
  "KAP (Kamuyu Aydınlatma Platformu), borsadaki şirketlerin ve fonların yasal açıklamalarını yaptığı resmî platformdur "
  "(kap.org.tr). Fonların izahnameleri, portföy raporları, tasfiye ve birleşme kararları burada yayımlanır."),
 ("SPK", ["spk nedir", "sermaye piyasası kurulu", "sermaye piyasasi kurulu"],
  "SPK (Sermaye Piyasası Kurulu), Türkiye'de sermaye piyasalarını düzenleyen ve denetleyen kurumdur. Fonların kuruluşunu "
  "onaylar, portföy yönetim şirketlerine ve aracı kurumlara izin verir, izinsiz yatırım danışmanlığı gibi faaliyetlere karşı "
  "işlem yapar."),
 ("MKK", ["mkk", "merkezi kayıt"],
  "MKK (Merkezi Kayıt Kuruluşu), sermaye piyasası araçlarının kaydi olarak tutulduğu kuruluştur. Hesabındaki hisse ve fonları "
  "e-YATIRIMCI hizmetinden görebilirsin; yatırımcı sayısı gibi piyasa istatistiklerini de yayımlar."),
 ("BDDK", ["bddk"],
  "BDDK (Bankacılık Düzenleme ve Denetleme Kurumu), bankaları ve finansal kiralama, faktoring gibi kuruluşları düzenleyen ve "
  "denetleyen kurumdur. Yatırım fonları ise SPK'nın alanındadır."),
 ("İzahname ve yatırımcı bilgi formu", ["izahname", "yatırımcı bilgi formu", "yatirimci bilgi formu", "kid"],
  "İzahname, fonun yatırım stratejisini, risklerini, ücretlerini ve kurallarını anlatan resmî belgedir. Yatırımcı bilgi formu "
  "(ya da temel yatırımcı bilgi dokümanı) bunun kısa özetidir ve risk değerini de içerir. İkisi de KAP'ta ve fon şirketinin "
  "sitesinde bulunur."),
 ("Nitelikli yatırımcı", ["nitelikli yatırımcı", "nitelikli yatirimci"],
  "Nitelikli yatırımcı, SPK düzenlemelerinde belirli bir finansal varlık büyüklüğüne ya da deneyime sahip yatırımcılar için "
  "kullanılan kavramdır. Serbest fonların çoğu yalnızca nitelikli yatırımcılara satılabilir. Güncel eşik için aracı kurumuna "
  "ya da SPK düzenlemelerine bakmak gerekir."),
 ("Bireysel emeklilik (BES)", ["bes nedir", "bireysel emeklilik", "devlet katkısı", "devlet katkisi"],
  "BES (Bireysel Emeklilik Sistemi), emeklilik için uzun vadeli birikim yapılan, katkıların emeklilik yatırım fonlarında "
  "değerlendirildiği sistemdir. Devlet, ödenen katkıya belirli oranda devlet katkısı ekler; bunun tamamını almak için sistemde "
  "belirli süre kalma ve yaş koşulları vardır. Güncel oran ve koşullar için EGM ve şirketinin bilgilendirmelerine bakmak gerekir."),
 ("Ons ve gram altın", ["ons", "gram altın", "gram altin"],
  "Ons, uluslararası piyasada altın fiyatlarının verildiği birimdir (yaklaşık 31,1 gram) ve dolar cinsindendir. Gram altının "
  "TL fiyatı kabaca ons fiyatı × dolar/TL kuru ÷ 31,1 ile bulunur. Bu yüzden altın fonları hem ons fiyatından hem kurdan etkilenir."),
 ("Kripto varlık", ["kripto", "bitcoin"],
  "Kripto varlıklar, dağıtık defter teknolojisiyle oluşturulan dijital varlıklardır. Fiyat dalgalanmaları çok yüksektir ve "
  "mevduat sigortası ya da yatırımcı tazmin mekanizması kapsamında değildir. Türkiye'de kripto varlık hizmet sağlayıcıları "
  "SPK'nın iznine ve denetimine tabidir. MERCEK şu an kripto varlıkları kapsamıyor."),
 ("Bileşik getiri", ["bileşik getiri", "bilesik getiri", "bileşik faiz", "bilesik faiz"],
  "Bileşik getiri, kazancın da yeniden kazanç getirmesidir. Örneğin yılda %10 kazandıran bir yatırım iki yılda %20 değil "
  "%21 kazandırır (1,1 × 1,1 = 1,21). Fonlarda kazanç fiyatın içinde kaldığı için getiri doğal olarak bileşik büyür."),
 ("Anapara", ["anapara", "ana para"],
  "Anapara, yatırıma başlangıçta koyduğun paradır. Yatırım fonlarında anapara garantisi yoktur (anapara koruma amaçlı fonlar "
  "dışında, onlarda da garanti değil 'koruma amacı' vardır); değer anaparanın altına inebilir."),
 ("Aracı kurum", ["aracı kurum", "araci kurum"],
  "Aracı kurum, hisse, fon ve diğer sermaye piyasası araçlarının alım satımına aracılık eden, SPK'dan izinli kuruluştur. "
  "Bankaların yatırım hizmetleri de benzer izinlerle yürütülür."),
 ("Yatırım danışmanlığı", ["yatırım danışmanlığı", "yatirim danismanligi", "yatırım tavsiyesi", "yatirim tavsiyesi"],
  "Yatırım danışmanlığı, bir kişiye kendi durumuna göre belirli bir yatırımı alma ya da satma önerisinde bulunmaktır ve "
  "Türkiye'de SPK izni gerektirir. Sosyal medyada izinsiz 'al-sat' önerisi vermek yasaktır. MERCEK bu yüzden al/sat önerisi "
  "vermez; yalnızca kaynaklı bilgi sunar."),
]

# Fon türü sorularında fon_profili'ndeki ayrıntılı profiller kullanılır.
FON_TURLERI = [
 ("para", ["para piyasası", "para piyasasi", "likit fon"]),
 ("yabanci_hisse", ["yabancı hisse", "yabanci hisse", "yurt dışı hisse", "yurt disi hisse"]),
 ("hisse", ["hisse fon", "hisse senedi fon", "hisse yoğun", "hisse yogun"]),
 ("altin", ["altın fon", "altin fon", "kıymetli maden", "kiymetli maden"]),
 ("borc", ["borçlanma araçları fon", "borclanma araclari fon", "tahvil fon", "bono fon", "kısa vadeli borçlanma"]),
 ("doviz", ["eurobond fon", "döviz fon", "doviz fon", "dolar fon"]),
 ("degisken", ["değişken fon", "degisken fon", "çoklu varlık", "coklu varlik"]),
 ("karma", ["karma fon"]),
 ("fon_sepeti", ["fon sepeti"]),
 ("endeks", ["endeks fon"]),
 ("serbest", ["serbest fon"]),
 ("emeklilik", ["emeklilik fon", "emeklilik yatırım fon", "bes fon"]),
]


def _match(qn, keys):
    for k in keys:
        kn = norm(k)
        i = qn.find(kn)
        if i < 0:
            continue
        # kelime başında başlasın ("repo" "ters repo"nun içinde, "ons" "fonsuz" içinde eşleşmesin)
        if i > 0 and qn[i - 1].isalnum():
            continue
        return i, i + len(kn)
    return None


def fon_turu_kartlari(question):
    qn = norm(question)
    out, used = [], []
    for key, keys in FON_TURLERI:
        m = _match(qn, keys)
        if not m or any(a <= m[0] < b for a, b in used):
            continue
        used.append(m)
        p = fon_profili.PROFILES.get(key)
        if p:
            out.append({"id": "fon_turu_" + key, "title": p["ad"] + " nedir?", "text": [p["ne"]],
                        "list": [f"<b>Risk:</b> {p['risk']}", f"<b>Uygun vade:</b> {p['vade']}"]
                                + [f"<b>Kimler için mantıklı olabilir:</b> {u}" for u in p["uygun"][:2]]
                                + [f"<b>Dikkat:</b> {d}" for d in p["dikkat"][:2]]})
    return out[:2], used


def terimler(question, skip_spans=()):
    """Sorudaki terimleri bulur. Uzun ifade önce: 'ters repo' eşleşince 'repo' ayrıca gösterilmez."""
    qn = norm(question)
    found, spans = [], list(skip_spans)
    order = sorted(TERIMLER, key=lambda t: -max(len(k) for k in t[1]))
    for title, keys, text in order:
        m = _match(qn, keys)
        if not m or any(not (m[1] <= a or m[0] >= b) for a, b in spans):
            continue
        spans.append(m)
        found.append((m[0], {"term": title, "text": text}))
    found.sort(key=lambda x: x[0])
    return [f for _, f in found][:3]
