using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace GenghisEditor {
    class PixelView : Control {
        Bitmap bitmap;
        public void ShowImage(Bitmap image){if(bitmap!=null)bitmap.Dispose();bitmap=image;Invalidate();}
        public PixelView(){DoubleBuffered=true;BackColor=Color.FromArgb(29,37,35);}
        protected override void OnPaint(PaintEventArgs e) {
            base.OnPaint(e);if(bitmap==null)return;
            int scale=Math.Max(1,Math.Min((Width-16)/bitmap.Width,(Height-16)/bitmap.Height));
            int w=bitmap.Width*scale,h=bitmap.Height*scale;
            e.Graphics.InterpolationMode=InterpolationMode.NearestNeighbor;
            e.Graphics.PixelOffsetMode=PixelOffsetMode.Half;
            e.Graphics.DrawImage(bitmap,new Rectangle((Width-w)/2,(Height-h)/2,w,h),0,0,bitmap.Width,bitmap.Height,GraphicsUnit.Pixel);
        }
        protected override void Dispose(bool disposing){if(disposing && bitmap!=null)bitmap.Dispose();base.Dispose(disposing);}
    }

    public class Editor : Form {
        [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
        [STAThread] public static void Main(string[] args) {
            SetProcessDPIAware();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Editor(args.Length>0?args[0]:null));
        }
        readonly ComboBox mode=Combo(), campaign=Combo();
        readonly TextBox filter=new TextBox();
        readonly ListBox list=new ListBox();
        readonly PixelView picture=new PixelView();
        readonly Label title=new Label(), detail=new Label(), slot=new Label(), status=new Label();
        readonly FlowLayoutPanel facts=new FlowLayoutPanel(), commands=new FlowLayoutPanel(), palette=new FlowLayoutPanel();
        readonly Button save, assign, import, export;
        readonly TableLayoutPanel shelf=new TableLayoutPanel(), body=new TableLayoutPanel();
        Disc disc;
        Person selected;
        int imageId; bool updating, imageAvailable;
        readonly string initial;
        static readonly string[] Stats={"Политика","Военное искусство","Лидерство","Харизма"};
        static readonly string[] Grades={"E","D","C","B","A"};
        static readonly Color Ink=Color.FromArgb(35,51,46),Paper=Color.FromArgb(248,246,240);
        static ComboBox Combo(){return new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,IntegralHeight=false};}
        static Button ButtonFor(string label,EventHandler click){
            var b=new Button{Text=label,AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,Padding=new Padding(8,3,8,3),FlatStyle=FlatStyle.System};
            b.Click+=click;return b;
        }
        static Label LabelFor(string s){return new Label{Text=s,AutoSize=true,Margin=new Padding(0,5,0,4)};}
        public Editor(string path) {
            initial=path; Text="Genghis Khan II · Редактор Sega CD";
            Font=new Font("Segoe UI",10); ForeColor=Ink;BackColor=Paper;AutoScaleMode=AutoScaleMode.Dpi;
            MinimumSize=new Size(810,590);Size=new Size(1010,735);StartPosition=FormStartPosition.CenterScreen;
            var root=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=3};
            root.RowStyles.Add(new RowStyle(SizeType.Absolute,64));root.RowStyles.Add(new RowStyle(SizeType.Percent,100));root.RowStyles.Add(new RowStyle(SizeType.Absolute,32));Controls.Add(root);
            var bar=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1,BackColor=Ink,Margin=Padding.Empty,Padding=new Padding(12,9,12,8)};
            bar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
            bar.Controls.Add(new Label{Text="Genghis Khan II  /  Sega CD",ForeColor=Color.White,Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft,Font=new Font("Georgia",17)},0,0);
            bar.Controls.Add(ButtonFor("Открыть диск…",delegate{OpenDialog();}),1,0);
            save=ButtonFor("Сохранить копию…",delegate{SaveDisc();});bar.Controls.Add(save,2,0);root.Controls.Add(bar,0,0);
            var split=new SplitContainer{Dock=DockStyle.Fill,FixedPanel=FixedPanel.Panel1,SplitterWidth=5,SplitterDistance=315,Width=960,Margin=new Padding(10)};
            split.SplitterDistance=315;root.Controls.Add(split,0,1);
            shelf.Dock=DockStyle.Fill;shelf.ColumnCount=1;shelf.RowCount=7;shelf.Padding=new Padding(3,0,9,0);
            for(int j=0;j<6;j++)shelf.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            shelf.RowStyles.Add(new RowStyle(SizeType.Percent,100));split.Panel1.Controls.Add(shelf);
            shelf.Controls.Add(LabelFor("Раздел"),0,0);mode.Items.AddRange(new[]{"Персонажи","Иллюстрации ордо","Все портреты","Справочник игры"});mode.SelectedIndex=0;
            mode.Dock=DockStyle.Top;shelf.Controls.Add(mode,0,1);shelf.Controls.Add(LabelFor("Кампания"),0,2);
            campaign.Items.AddRange(Disc.Campaigns);campaign.SelectedIndex=0;campaign.Dock=DockStyle.Top;shelf.Controls.Add(campaign,0,3);
            shelf.Controls.Add(LabelFor("Поиск по имени, державе или номеру"),0,4);filter.Dock=DockStyle.Top;shelf.Controls.Add(filter,0,5);
            list.Dock=DockStyle.Fill;list.IntegralHeight=false;list.HorizontalScrollbar=true;list.BorderStyle=BorderStyle.FixedSingle;shelf.Controls.Add(list,0,6);
            body.Dock=DockStyle.Fill;body.ColumnCount=1;body.RowCount=6;body.Padding=new Padding(7,0,3,0);
            body.RowStyles.Add(new RowStyle(SizeType.AutoSize));body.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            body.RowStyles.Add(new RowStyle(SizeType.Percent,100));
            for(int j=0;j<3;j++)body.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            split.Panel2.Controls.Add(body);
            title.AutoSize=true;title.Font=new Font("Georgia",18);title.Margin=new Padding(0,2,0,3);body.Controls.Add(title,0,0);
            detail.AutoSize=true;detail.Margin=new Padding(0,0,0,7);body.Controls.Add(detail,0,1);
            picture.Dock=DockStyle.Fill;body.Controls.Add(picture,0,2);
            var below=new FlowLayoutPanel{Dock=DockStyle.Top,AutoSize=true,FlowDirection=FlowDirection.TopDown,WrapContents=false};
            palette.AutoSize=true;palette.WrapContents=false;below.Controls.Add(palette);
            slot.AutoSize=true;below.Controls.Add(slot);body.Controls.Add(below,0,3);
            facts.AutoSize=true;facts.Dock=DockStyle.Top;body.Controls.Add(facts,0,4);
            commands.Dock=DockStyle.Top;commands.AutoSize=true;body.Controls.Add(commands,0,5);
            import=ButtonFor("Заменить картинку…",delegate{ImportImage();});export=ButtonFor("Экспорт PNG…",delegate{ExportImage();});
            assign=ButtonFor("Назначить портрет…",delegate{AssignFace();});commands.Controls.AddRange(new Control[]{import,export,assign});
            status.Dock=DockStyle.Fill;status.Padding=new Padding(12,0,0,0);status.TextAlign=ContentAlignment.MiddleLeft;status.AutoEllipsis=true;root.Controls.Add(status,0,2);
            mode.SelectedIndexChanged+=delegate{filter.Clear();RefreshList();};campaign.SelectedIndexChanged+=delegate{RefreshList();};
            filter.TextChanged+=delegate{RefreshList();};list.SelectedIndexChanged+=delegate{if(!updating)Render();};
            FormClosing+=delegate(object s,FormClosingEventArgs e){if(!CanLeave())e.Cancel=true;};
            Shown+=delegate{
                string pathToOpen=initial;
                if(pathToOpen==null) {
                    string dir=AppDomain.CurrentDomain.BaseDirectory;
                    pathToOpen=new[]{@"..\build\playable-dub\game.cue",@"..\dub\game.cue"}.Select(p=>Path.GetFullPath(Path.Combine(dir,p)))
                        .FirstOrDefault(p=>File.Exists(p) && File.Exists(Path.Combine(Path.GetDirectoryName(p),"track01.iso")));
                }
                if(pathToOpen!=null)OpenDisc(pathToOpen);else RefreshList();
            };
        }
        bool IsCard{get{return mode.SelectedIndex==1;}}
        bool CanLeave(){return disc==null || !disc.Dirty || MessageBox.Show(this,"Закрыть текущие правки без сохранения копии?","Несохранённые изменения",MessageBoxButtons.YesNo,MessageBoxIcon.Question)==DialogResult.Yes;}
        void Error(Exception e){MessageBox.Show(this,e.Message,"Редактор Sega CD",MessageBoxButtons.OK,MessageBoxIcon.Warning);}
        void OpenDialog(){
            using(var f=new OpenFileDialog{Filter="Диски Sega CD (*.cue;*.iso)|*.cue;*.iso",Title="Открыть диск Genghis Khan II"})
                if(f.ShowDialog(this)==DialogResult.OK && CanLeave())OpenDisc(f.FileName);
        }
        void OpenDisc(string path){
            try{var next=new Disc(path);disc=next;filter.Clear();RefreshList();}catch(Exception e){Error(e);RefreshList();}
        }
        void RefreshList(){
            updating=true;list.BeginUpdate();
            try{
                list.Items.Clear();campaign.Enabled=mode.SelectedIndex==0 && disc!=null;
                string q=filter.Text.Trim();
                if(disc!=null && (mode.SelectedIndex==0 || mode.SelectedIndex==3)) {
                    var records=mode.SelectedIndex==3?disc.Catalogue:disc.People.Where(p=>p.Scenario==campaign.SelectedIndex);
                    foreach(var p in records.Where(p=>p.ToString().IndexOf(q,StringComparison.CurrentCultureIgnoreCase)>=0))
                        list.Items.Add(p);
                }else if(disc!=null){
                    int count=IsCard?disc.Cards.Count:Disc.FaceCount;
                    for(int i=0;i<count;i++){
                        var item=new Entry(i,IsCard?disc.Cards[i]:"Портрет "+i.ToString("0000"));
                        if(item.Text.IndexOf(q,StringComparison.CurrentCultureIgnoreCase)>=0)list.Items.Add(item);
                    }
                }
                if(list.Items.Count>0)list.SelectedIndex=0;
            }finally{list.EndUpdate();updating=false;}Render();
        }
        sealed class Entry {
            public readonly int Id;public readonly string Text;
            public Entry(int id,string text){Id=id;Text=text;}
            public override string ToString(){return Text;}
        }
        void Status(){status.Text=disc==null?"Откройте CUE игры или ISO первой дорожки.":(disc.Dirty?"Есть изменения   ·   ":"")+ (disc.Cue??disc.Source);}
        static void ClearControls(Control c){while(c.Controls.Count>0)c.Controls[0].Dispose();}
        void Render(){
            updating=true;
            try {
                selected=list.SelectedItem as Person;imageAvailable=list.SelectedItem!=null;
                ClearControls(facts);ClearControls(palette);slot.Text="";detail.Text="";picture.ShowImage(null);
                import.Enabled=export.Enabled=imageAvailable;assign.Visible=selected!=null;save.Enabled=disc!=null;
                if(!imageAvailable){title.Text=disc==null?"Откройте диск":"Ничего не найдено";Status();return;}
                imageId=selected==null?((Entry)list.SelectedItem).Id:disc.FaceOf(selected);
                title.Text=selected==null?list.SelectedItem.ToString():selected.Name;
                detail.Text=selected==null?(IsCard?"Иллюстрация встречи в ордо":"Банк портретов Sega CD"):selected.Group+"  /  "+(selected.Scenario<0?"Справочник игры":Disc.Campaigns[selected.Scenario]);
                picture.ShowImage(disc.Picture(IsCard,imageId));
                foreach(var c in disc.Colors(IsCard))palette.Controls.Add(new Panel{Width=17,Height=11,Margin=new Padding(0,2,1,1),BackColor=c});
                if(IsCard)slot.Text="80 × 160 пикселей   ·   16 цветов";
                else {
                    int count=disc.People.Count(p=>disc.FaceOf(p)==imageId);
                    slot.Text="40 × 48   ·   Портрет "+imageId+"   ·   Записей в кампаниях: "+count;
                }
                if(selected!=null && (selected.Role!=Role.Biography || selected.Grades>=0))ShowStats();
                Status();
            }catch(Exception e){picture.ShowImage(null);import.Enabled=export.Enabled=false;status.Text=e.Message;}
            finally{updating=false;}
        }
        void ShowStats() {
            bool wife=selected.Role==Role.Wife;
            for(int j=0;j<4;j++) {
                int stat=j;var box=Combo();box.Width=wife?82:65;
                box.Items.AddRange(wife?new[]{"Нет","Да"}:Grades);
                int g=disc.Grade(selected,stat);box.SelectedIndex=g<box.Items.Count?g:-1;
                box.SelectedIndexChanged+=delegate{if(!updating && box.SelectedIndex>=0)try{disc.SetGrade(selected,stat,box.SelectedIndex);Status();}catch(Exception e){Error(e);Render();}};
                Field((wife?"Детям · ":"")+Stats[j],box);
            }
            if(selected.Age>=0){
                var age=new NumericUpDown{Minimum=0,Maximum=255,Width=65,Value=disc.Bytes[selected.Age]};
                age.ValueChanged+=delegate{if(!updating){disc.SetAge(selected,(int)age.Value);Status();}};Field("Возраст",age);
            }
            if(selected.Role==Role.Officer) {
                var now=new NumericUpDown{Minimum=0,Maximum=15,Width=65,Value=disc.Health(selected,false)};
                var max=new NumericUpDown{Minimum=0,Maximum=15,Width=65,Value=disc.Health(selected,true)};
                now.ValueChanged+=delegate{if(!updating){if(now.Value>max.Value)max.Value=now.Value;disc.SetHealth(selected,(int)now.Value,(int)max.Value);Status();}};
                max.ValueChanged+=delegate{if(!updating){if(now.Value>max.Value)now.Value=max.Value;disc.SetHealth(selected,(int)now.Value,(int)max.Value);Status();}};
                Field("Силы",now);Field("Максимум сил",max);
            }
        }
        void Field(string text,Control control){
            var field=new FlowLayoutPanel{AutoSize=true,FlowDirection=FlowDirection.TopDown,WrapContents=false,Margin=new Padding(1,1,7,2)};
            field.Controls.Add(LabelFor(text));field.Controls.Add(control);facts.Controls.Add(field);
        }
        void AssignFace(){
            if(selected==null)return;
            using(var f=new Form{Text="Назначить портрет · "+selected.Name,StartPosition=FormStartPosition.CenterParent,ClientSize=new Size(350,322),Font=Font,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false}){
                var n=new NumericUpDown{Minimum=selected.Female?74:0,Maximum=Disc.FaceCount-1,Value=imageId,Left=160,Top=12,Width=100};
                f.Controls.Add(new Label{Text="Номер портрета",Left=16,Top=16,AutoSize=true});f.Controls.Add(n);
                var view=new PixelView{Left=12,Top=52,Width=326,Height=210};f.Controls.Add(view);view.ShowImage(disc.Picture(false,imageId));
                n.ValueChanged+=delegate{view.ShowImage(disc.Picture(false,(int)n.Value));};
                var ok=ButtonFor("Назначить",delegate{f.DialogResult=DialogResult.OK;});ok.Location=new Point(12,274);f.Controls.Add(ok);f.AcceptButton=ok;
                if(f.ShowDialog(this)==DialogResult.OK){disc.SetFace(selected,(int)n.Value);Render();}
            }
        }
        void ImportImage(){
            using(var file=new OpenFileDialog{Filter="Изображения|*.png;*.jpg;*.jpeg;*.bmp;*.gif",Title="Выберите новую картинку"}){
                if(file.ShowDialog(this)!=DialogResult.OK)return;
                try{using(var input=new Bitmap(file.FileName))using(var fitted=disc.Fit(input,IsCard,imageId)){
                    using(var f=new Form{Text="Замена изображения",StartPosition=FormStartPosition.CenterParent,ClientSize=new Size(520,505),Font=Font,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false}){
                        bool personal=selected!=null;
                        var view=new PixelView{Left=12,Top=12,Width=496,Height=287};view.ShowImage(new Bitmap(fitted));f.Controls.Add(view);
                        var choice=new CheckBox{Left=12,Top=309,Width=494,Height=28,Visible=personal,Checked=personal,Text="Выбрать отдельный слот для этой записи"};
                        f.Controls.Add(choice);
                        var help=new Label{Left=12,Top=345,Width=490,Height=80};f.Controls.Add(help);
                        Action note=delegate{
                            help.Text=IsCard?"Игра покажет эту картинку при выборе данной иллюстрации ордо.":
                                personal && choice.Checked?"Другие записи кампаний и справочника сохранят свои портреты. Такой тип лица может встретиться у случайно созданных персонажей.":
                                "Картинка изменится у всех, кто использует портрет "+imageId+", включая другие кампании.";
                        };choice.CheckedChanged+=delegate{note();};note();
                        var ok=ButtonFor("Применить",delegate{f.DialogResult=DialogResult.OK;});ok.Location=new Point(12,446);f.Controls.Add(ok);f.AcceptButton=ok;
                        var cancel=ButtonFor("Отмена",delegate{f.DialogResult=DialogResult.Cancel;});cancel.Location=new Point(154,446);f.Controls.Add(cancel);f.CancelButton=cancel;
                        if(f.ShowDialog(this)!=DialogResult.OK)return;
                        int target=imageId;
                        if(personal && choice.Checked && (imageId<118 || disc.People.Concat(disc.Catalogue).Count(p=>disc.FaceOf(p)==imageId)>1))
                            target=disc.UnassignedFace(selected);
                        disc.PutPicture(IsCard,target,fitted);
                        if(personal && choice.Checked)disc.SetFace(selected,target);
                    }
                }}catch(Exception e){Error(e);}finally{Render();}
            }
        }
        void ExportImage(){
            using(var f=new SaveFileDialog{Filter="PNG|*.png",FileName=(IsCard?"ordo-":"face-")+imageId+".png"}){
                if(f.ShowDialog(this)!=DialogResult.OK)return;
                try{using(var b=disc.Picture(IsCard,imageId))b.Save(f.FileName,ImageFormat.Png);}catch(Exception e){Error(e);}
            }
        }
        void SaveDisc(){
            bool cue=disc.Cue!=null;string src=disc.Cue??disc.Source,dir=Path.GetDirectoryName(src),name="game-edited";
            for(int i=2;File.Exists(Path.Combine(dir,name+".iso")) || File.Exists(Path.Combine(dir,name+".cue"));i++)name="game-edited-"+i;
            using(var f=new SaveFileDialog{Title="Сохранить игру под новым именем",InitialDirectory=dir,FileName=name,Filter=cue?"Комплект Sega CD|*.cue":"Дорожка данных|*.iso"}){
                if(f.ShowDialog(this)!=DialogResult.OK)return;
                try{UseWaitCursor=true;string saved=disc.SaveCopy(f.FileName);Status();UseWaitCursor=false;MessageBox.Show(this,"Копия сохранена.\n"+saved+(cue?"\n\nОткройте этот CUE в эмуляторе.":""),"Редактор Sega CD");}catch(Exception e){Error(e);}finally{UseWaitCursor=false;}
            }
        }
    }
}
