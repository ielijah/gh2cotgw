using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace GenghisEditor {
    public enum Role { Officer, Child, Wife, CourtChild, Biography }

    public sealed class Person {
        public string Name, Group;
        public int Scenario, Record, Face, Age, Grades, Flags;
        public bool Female;
        public Role Role;
        public override string ToString() { return Name + "   ·   " + Group; }
    }

    public sealed partial class Disc {
        public static readonly string[] Campaigns = { "Стяг Монголии · 1184", "Война Гэмпэй · 1180", "Путь Чингисхана · 1206", "Эпоха Юань · 1271", "Покорение мира · 1185" };
        public static readonly string[] Cultures = { "Монголия", "Центральная Азия", "Южная Азия", "Япония", "Западная Европа", "Восточная Европа", "Ближний Восток", "Восточная Азия" };
        public const int FaceCount = 0x776;
        public readonly List<Person> People = new List<Person>();
        public readonly List<Person> Catalogue = new List<Person>();
        public readonly List<string> Cards = new List<string>();
        public readonly byte[] Bytes;
        public readonly string Source, Cue;
        public bool Dirty;
        const int Sector = 2048, MainLoad = 0xc000, InitLoad = 0x66000;
        readonly Dictionary<int,string> pairs = new Dictionary<int,string>(), names = new Dictionary<int,string>();
        readonly List<string> extraCards = new List<string>();
        readonly Dictionary<string,int> files = new Dictionary<string,int>(), sizes = new Dictionary<string,int>();
        int main, init, graphics, extended, childHook = -1;
        Color[] faceColors, cardColors;
        public int Word(int p) { return Bytes[p] * 256 + Bytes[p+1]; }
        int Long(int p) { return (Word(p) << 16) | Word(p+2); }
        void SetWord(int p, int v) { Bytes[p]=(byte)(v>>8); Bytes[p+1]=(byte)v; }
        static void Require(bool ok, string why) { if (!ok) throw new InvalidDataException(why); }
        int Location(string file, int cpu, int load, int length) {
            long off = (long)cpu-load;
            Require(off>=0 && off+length<=sizes[file], "Адрес за пределами " + file);
            return files[file]+(int)off;
        }
        int Init(int addr, int size) { return Location("INIT.PRG;1",addr,InitLoad,size); }
        int Main(int addr, int size) { return Location("SMAIN.PRG;1",addr,MainLoad,size); }
        static readonly Regex CueFile = new Regex(@"^\s*FILE\s+""([^""\r\n]+)""\s+(\w+)[^\S\r\n]*\r?$",RegexOptions.Multiline | RegexOptions.IgnoreCase);
        static Match DataTrack(string cue) {
            var m=CueFile.Match(cue);
            Require(m.Success && m.Groups[2].Value.Equals("BINARY",StringComparison.OrdinalIgnoreCase) &&
                Regex.IsMatch(cue.Substring(m.Index+m.Length),@"^\s*TRACK\s+01\s+MODE1/2048\b",RegexOptions.IgnoreCase),
                "Нужен диск с отдельной дорожкой TRACK 01 MODE1/2048 (ISO).");
            return m;
        }
        public Disc(string path) {
            path=Path.GetFullPath(path);
            if (Path.GetExtension(path).Equals(".cue",StringComparison.OrdinalIgnoreCase)) {
                Cue=path;
                var match=DataTrack(File.ReadAllText(path));
                path=Path.Combine(Path.GetDirectoryName(path),match.Groups[1].Value);
            }
            Source=path;
            Require(new FileInfo(path).Length<=64*1024*1024, "Выберите ISO первой дорожки Sega CD или её CUE.");
            Bytes=File.ReadAllBytes(path);
            Require(Bytes.Length>=21*Sector && Bytes.Length%Sector==0 &&
                Encoding.ASCII.GetString(Bytes,0,14)=="SEGADISCSYSTEM" &&
                Encoding.ASCII.GetString(Bytes,16*Sector+1,5)=="CD001" &&
                Encoding.ASCII.GetString(Bytes,16*Sector+40,32).Trim()=="MCD_GH2",
                "Этот файл не распознан как ISO Genghis Khan II для Sega CD.");
            int root=16*Sector+156;
            int start=checked(BitConverter.ToInt32(Bytes,root+2)*Sector), size=BitConverter.ToInt32(Bytes,root+10);
            Require(start>=0 && size>0 && (long)start+size<=Bytes.Length,"Повреждён каталог ISO.");
            for(int p=start;p<start+size;) {
                int n=Bytes[p];
                if(n==0){p=(p/Sector+1)*Sector;continue;}
                Require(n>=34 && p+n<=start+size && 33+Bytes[p+32]<=n,"Повреждена запись каталога ISO.");
                if((Bytes[p+25]&2)==0) {
                    string key=Encoding.ASCII.GetString(Bytes,p+33,Bytes[p+32]);
                    int pos=checked(BitConverter.ToInt32(Bytes,p+2)*Sector), len=BitConverter.ToInt32(Bytes,p+10);
                    Require(pos>=0 && len>=0 && (long)pos+len<=Bytes.Length,"Некорректная длина файла " + key);
                    files.Add(key,pos); sizes.Add(key,len);
                }
                p+=n;
            }
            main=Main(MainLoad,0x48d64); init=Init(InitLoad,0x151ae);
            graphics=Location("GH2GRP.DAT;1",0,0,0x235*Sector+FaceCount*1024);
            int overlay=Location("XXX.PRG;1",0,0,0x4e08);
            faceColors=Palette(main+0x48d44); cardColors=Palette(overlay+0x4de8);
            using(var reader=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("labels"),Encoding.UTF8)) {
                string line;
                while((line=reader.ReadLine())!=null) {
                    var a=line.Split('\t');
                    if(a[0]=="P") pairs[Convert.ToInt32(a[1],16)]=a[2];
                    if(a[0]=="N") names[Convert.ToInt32(a[1],16)]=a[2];
                    if(a[0]=="C") extraCards.Add(Cultures[int.Parse(a[1])]+" · "+a[2]);
                }
            }
            for(int j=0;j<11;j++) Cards.Add("Оригинал · "+(j+1).ToString("00"));
            if(files.TryGetValue("G2HAREM.DAT;1",out extended)) {
                int n=sizes["G2HAREM.DAT;1"]/8192;
                Require(n*8192==sizes["G2HAREM.DAT;1"],"Повреждён банк иллюстраций ордо.");
                for(int j=0;j<n;j++) Cards.Add(n==extraCards.Count?extraCards[j]:"Дополнительная · "+(j+1));
            }
            LoadPeople();
            LoadCatalogue();
        }
        string NameAt(int p,int limit=15) {
            int n=0; while(n<limit && p+n<Bytes.Length && Bytes[p+n]!=0)n++;
            if(n==0)return "";
            string value;
            if(Bytes[p]>=0xf0 && Bytes[p]<=0xfa) {
                var b=new StringBuilder(); int j=0;
                while(j<n) {
                    if(j+1<n && pairs.TryGetValue(Word(p+j),out value)){b.Append(value);j+=2;}
                    else {b.Append(Bytes[p+j]<128?(char)Bytes[p+j]:'?');j++;}
                }
                return b.ToString().Trim();
            }
            if(names.TryGetValue(p-main,out value)) return value;
            return Encoding.GetEncoding(932).GetString(Bytes,p,n).Replace("\u001bK","").Replace("\u001bH","").Trim();
        }
        Person Native(int p, Role role, int sc, string group) {
            bool officer=role==Role.Officer, wife=role==Role.Wife;
            int flag=p+(officer?23:wife?17:19);
            if((Bytes[flag]&128)!=0 || Bytes[p]==0)return null;
            return new Person{Name=NameAt(p), Role=role, Group=group, Scenario=sc, Record=p, Flags=flag,
                Age=wife?-1:p+(officer?21:16), Grades=wife?-1:p+(officer?19:17),
                Face=p+(officer?24:20), Female=wife || (!officer && (Bytes[flag]&32)!=0)};
        }
        void Add(Person person){if(person!=null)People.Add(person);}
        void LoadCatalogue() {
            for(int j=0;j<342;j++){
                int p=Init(InitLoad+0x15232+j*20,20);
                Catalogue.Add(new Person{Role=Role.Biography,Scenario=-1,Name=NameAt(p),Group="Полководцы",Record=p,Face=p+18,Grades=p+16,Age=-1});
            }
            int childCount=Word(init+0x3c5a);
            int counters=Init(Long(init+0x3c7a),10),wifeCount=0;
            for(int j=0;j<10;j++)wifeCount+=Bytes[counters+j];
            for(int kind=0;kind<2;kind++) {
                bool wife=kind==1;int count=wife?wifeCount:childCount;
                int name=Init(Long(init+(wife?0x317a:0x3070)),count*4);
                int faces=Init(Long(init+(wife?0x30e6:0x3018)),count*2);
                int sexes=wife?0:Init(Long(init+0x3002),count*2);
                for(int j=0;j<count;j++){
                    int pointer=Long(name+4*j);
                    int addr=pointer<InitLoad?Main(pointer,1):Init(pointer,1);
                    Catalogue.Add(new Person{Role=Role.Biography,Scenario=-1,Name=NameAt(addr,48),Group=wife?"Супруги":"Дети",
                        Face=faces+2*j,Grades=-1,Age=-1,Female=wife || Word(sexes+j*2)!=1});
                }
            }
        }
        static byte[] Hex(string hex) {
            return Enumerable.Range(0,hex.Length/2).Select(j=>Convert.ToByte(hex.Substring(j*2,2),16)).ToArray();
        }
        bool Match(int p,byte[] sig){return p>=0 && p+sig.Length<=Bytes.Length && !sig.Where((v,j)=>Bytes[p+j]!=v).Any();}
        int Find(int start,int end,string pattern) {
            var needle=Hex(pattern);
            for(int p=start;p+needle.Length<=end;p+=2)if(Match(p,needle))return p;
            return -1;
        }
        void LoadPeople() {
            // INIT's patched marriage hook points to the wife table loader. The child
            // loader follows it. The original Japanese disc has neither extension.
            int wives=-1,kids=-1;
            if(Word(init+0x11f2)==0x4eb9) {
                int assign=Init(Long(init+0x11f4),20);
                string lookup="700010390007fd1ee548207c";
                if(Match(assign+4,Hex(lookup))) {
                    wives=Init(Long(assign+16),20);
                    int next=Find(assign+20,Math.Min(assign+1800,init+sizes["INIT.PRG;1"]),lookup);
                    Require(next>=0,"Не распознана таблица семей этой сборки.");
                    kids=Init(Long(next+12),20);
                    int read=Find(next,Math.Min(next+256,init+sizes["INIT.PRG;1"]),"2258264a16d96600");
                    Require(read>=0 && Match(read+10,Hex("15580010")),"Не распознана запись ребёнка.");
                    childHook=read+14;
                }
            }
            for(int sc=0;sc<5;sc++) {
                int camp=Main(Long(init+0x15186+sc*4),0x1564);
                var countries=new string[33];
                for(int j=0;j<33;j++)countries[j]=NameAt(camp+0x11c8+28*j);
                for(int j=0;j<109;j++) {
                    int p=camp+2+j*26, owner=Bytes[p+16];
                    string group=owner<33?countries[owner]:"Вольный полководец";
                    Add(Native(p,Role.Officer,sc,group));
                }
                for(int j=0;j<6;j++) {
                    int addr=Long(init+0x1510e+sc*24+j*4);
                    if(addr==0)continue;
                    int p=Main(addr,338), cid=Bytes[init+0x15064+6*sc+j];
                    string label=cid<33?countries[cid]:"Двор";
                    for(int k=0;k<8;k++)Add(Native(p+k*26,Role.Officer,sc,label+" · двор"));
                    for(int k=0;k<5;k++)Add(Native(p+208+k*22,Role.Child,sc,label+" · дети"));
                }
                int total=sc<2?14:33;
                int wp=Main(Long(init+0x1519a+4*sc),total*22);
                var spouses=Enumerable.Range(0,total).Select(j=>Native(wp+j*22,Role.Wife,sc,"Ордо")).ToArray();
                if(wives>=0) {
                    int w=Init(Long(wives+4*sc),1);
                    for(int k=0;Bytes[w]!=255;w+=6,k++) {
                        Require(k<33 && Bytes[w]<total && Bytes[w+1]<33,"Повреждена таблица супруг.");
                        int slot=Bytes[w], addr=Long(w+2);
                        int row=addr==0?wp+slot*22:Init(addr,22);
                        spouses[slot]=Native(row,Role.Wife,sc,countries[Bytes[w+1]]+" · ордо");
                    }
                    int t=Init(Long(kids+4*sc),1);
                    for(int k=0;Bytes[t]!=255;k++) {
                        Require(k<33 && Bytes[t]<33,"Повреждена таблица детей.");
                        string label=countries[Bytes[t]]+" · дети"; int count=Bytes[t+1];t+=2;
                        for(int j=0;j<count;j++,t+=8)Add(new Person{Role=Role.CourtChild,Scenario=sc,Group=label,
                            Record=t,Name=NameAt(Init(Long(t),16)),Face=t+6,Age=t+4,Flags=t+5,Grades=-1,Female=(Bytes[t+5]&32)!=0});
                    }
                }
                foreach(var spouse in spouses)Add(spouse);
            }
            ReadChildGrades();
        }
        public int FaceOf(Person person) {
            int v=Word(person.Face);
            if(person.Female && v<0x8000)return v+74;
            if(!person.Female && v<120)return v;
            return 118+((v>>12)&7)*224+((v>>9)&7)%7*32+((v>>4)&31);
        }
        public void SetFace(Person person,int id) {
            Require(id>=(person.Female?74:0) && id<FaceCount,"Этот портрет недоступен для персонажа.");
            if(FaceOf(person)==id)return;
            int n=id-118;
            int code=id<118?id-(person.Female?74:0):0x8000 | (n/224<<12) | (n%224/32<<9) | ((n%32)<<4);
            SetWord(person.Face,code);Dirty=true;
        }
        public int UnassignedFace(Person person) {
            var taken=new HashSet<int>(People.Concat(Catalogue).Select(FaceOf));
            int current=FaceOf(person),culture=current>=118?(current-118)/224:0;
            // Generated faces are eligible for both sexes. Prefer the same culture.
            for(int j=0;j<1792;j++){
                int slot=118+(culture*224+j)%1792;
                if(!taken.Contains(slot))return slot;
            }
            throw new InvalidDataException("Все слоты портретов заняты стартовыми персонажами.");
        }
        public int Grade(Person p,int stat) {
            if(p.Role==Role.Wife)return (Bytes[p.Flags]>>stat)&1;
            if(p.Grades<0)return 2;
            return (Bytes[p.Grades+stat/2]>>((stat%2)*4))&7;
        }
        public void SetGrade(Person p,int stat,int value) {
            Require(stat>=0 && stat<4 && value>=0 && value<=(p.Role==Role.Wife?1:4),"Недопустимая характеристика.");
            if(Grade(p,stat)==value)return;
            if(p.Role==Role.CourtChild && p.Grades<0)InstallChildGrades();
            int pos=p.Role==Role.Wife?p.Flags:p.Grades+stat/2;
            int shift=p.Role==Role.Wife?stat:(stat%2)*4, mask=p.Role==Role.Wife?1:7;
            Bytes[pos]=(byte)((Bytes[pos]&~(mask<<shift))|(value<<shift));Dirty=true;
        }
        public void SetAge(Person p,int value) {
            Require(p.Age>=0 && value>=0 && value<=255,"Недопустимый возраст.");
            if(Bytes[p.Age]!=value){Bytes[p.Age]=(byte)value;Dirty=true;}
        }
        public int Health(Person p,bool maximum) {
            return (Bytes[p.Record+18]>>(maximum?4:0))&15;
        }
        public void SetHealth(Person p,int current,int maximum) {
            Require(p.Role==Role.Officer && current>=0 && current<=maximum && maximum<=15,"Силы должны быть в пределах 0–15.");
            int value=current | maximum<<4;
            if(Bytes[p.Record+18]!=value){Bytes[p.Record+18]=(byte)value;Dirty=true;}
        }
        Color[] Palette(int p) {
            return Enumerable.Range(0,16).Select(j=>{
                int v=Word(p+j*2);return Color.FromArgb((v&14)*255/14,((v>>4)&14)*255/14,((v>>8)&14)*255/14);
            }).ToArray();
        }
        public Color[] Colors(bool card){return card?cardColors:faceColors;}
        int PictureOffset(bool card,int id) {
            Require(id>=0 && id<(card?Cards.Count:FaceCount),"Номер изображения вне банка.");
            if(!card)return graphics+0x235*Sector+id*1024;
            return id<11?graphics+0x16b*Sector+id*8192:extended+(id-11)*8192;
        }
        static int TileByte(int x,int y,int width){return ((y/8)*(width/8)+x/8)*32+(y%8)*4+(x%8)/2;}
        public Bitmap Picture(bool card,int id) {
            int start=PictureOffset(card,id),w=card?80:40,h=card?160:48;
            var b=new Bitmap(w,h);var pal=Colors(card);
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                int n=(Bytes[start+TileByte(x,y,w)]>>(x%2==0?4:0))&15;
                b.SetPixel(x,y,n==0 && !(card && id>=11)?Color.FromArgb(0,pal[0]):pal[n]);
            }
            return b;
        }
        public Bitmap Fit(Bitmap input,bool card,int id) {
            int w=card?80:40,h=card?160:48;var result=new Bitmap(w,h);
            // Center crop to preserve proportions. Native-size pixels are sampled exactly.
            double scale=Math.Max((double)w/input.Width,(double)h/input.Height);
            var pal=Colors(card);
            for(int y=0;y<h;y++)for(int x=0;x<w;x++) {
                int sx=Math.Min(input.Width-1,(int)((x+.5-w/2.0)/scale+input.Width/2.0));
                int sy=Math.Min(input.Height-1,(int)((y+.5-h/2.0)/scale+input.Height/2.0));
                Color c=input.GetPixel(sx,sy);
                int best=0,dist=int.MaxValue;
                if(c.A>=128)for(int j=1;j<16;j++){
                    int dr=c.R-pal[j].R,dg=c.G-pal[j].G,db=c.B-pal[j].B;
                    int d=dr*dr+dg*dg+db*db;if(d<dist){dist=d;best=j;}
                }
                // In the additional cards slot zero is also pure black over the cleared plane.
                if(card && id>=11 && c.R==0 && c.G==0 && c.B==0 && pal[0].ToArgb()==Color.Black.ToArgb())best=0;
                result.SetPixel(x,y,best==0 && !(card && id>=11)?Color.FromArgb(0,pal[0]):pal[best]);
            }
            return result;
        }
        public void PutPicture(bool card,int id,Bitmap fitted) {
            int off=PictureOffset(card,id),w=card?80:40,h=card?160:48;
            Require(fitted.Width==w && fitted.Height==h,"Неверный размер картинки.");
            var pal=Colors(card);var raw=new byte[w*h/2];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                Color c=fitted.GetPixel(x,y);
                int n=c.A==0?0:Array.FindIndex(pal,card && id>=11?0:1,k=>k.ToArgb()==c.ToArgb());
                Require(n>=0,"Цвет отсутствует в палитре игры.");
                raw[TileByte(x,y,w)]|=(byte)(n<<(x%2==0?4:0));
            }
            if(!Match(off,raw)){Buffer.BlockCopy(raw,0,Bytes,off,raw.Length);Dirty=true;}
        }
        public string SaveCopy(string target) {
            target=Path.GetFullPath(target);
            string folder=Path.GetDirectoryName(target);
            string iso=Path.ChangeExtension(target,".iso"), cue=null, cueText=null;
            var tracks=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
            if(Cue!=null) {
                cue=Path.ChangeExtension(target,".cue");
                cueText=File.ReadAllText(Cue);var m=DataTrack(cueText);
                string sourceDir=Path.GetDirectoryName(Cue);
                foreach(Match track in CueFile.Matches(cueText).Cast<Match>().Reverse()) {
                    var g=track.Groups[1];string name=Path.GetFileName(iso);
                    if(track.Index!=m.Index) {
                        string from=Path.GetFullPath(Path.Combine(sourceDir,g.Value));
                        Require(File.Exists(from),"Нет дорожки " + g.Value);
                        if(String.Equals(sourceDir,folder,StringComparison.OrdinalIgnoreCase))continue;
                        name=Path.GetFileName(from);string to=Path.Combine(folder,name);
                        Require(!tracks.ContainsKey(to) || tracks[to]==from,"Две разные дорожки имеют имя "+name);
                        tracks[to]=from;
                    }
                    cueText=cueText.Remove(g.Index,g.Length).Insert(g.Index,name);
                }
            }
            Require(!File.Exists(iso) && (cue==null || !File.Exists(cue)),"Это имя уже занято. Выберите новое имя копии.");
            string temp=Path.Combine(folder,".gh2-"+Guid.NewGuid().ToString("N"));
            var created=new List<string>();
            try {
                foreach(var track in tracks) {
                    if(File.Exists(track.Key)) {
                        using(var hash=SHA256.Create())
                        using(var a=File.OpenRead(track.Value))
                        using(var b=File.OpenRead(track.Key))
                            Require(a.Length==b.Length && hash.ComputeHash(a).SequenceEqual(hash.ComputeHash(b)),
                                "В папке уже есть другая дорожка "+Path.GetFileName(track.Key)+". Выберите другую папку.");
                        continue;
                    }
                    File.Copy(track.Value,temp);File.Move(temp,track.Key);created.Add(track.Key);
                }
                File.WriteAllBytes(temp,Bytes);
                if(cue!=null)File.WriteAllText(temp+".cue",cueText,new UTF8Encoding(false));
                File.Move(temp,iso);created.Add(iso);
                if(cue!=null)File.Move(temp+".cue",cue);
            } catch { foreach(string file in created)File.Delete(file);throw; }
            finally { File.Delete(temp);File.Delete(temp+".cue"); }
            Dirty=false;return cue??iso;
        }
    }
}
