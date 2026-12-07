using System;
using System.Linq;

namespace GenghisEditor {
    public sealed partial class Disc {
        // The Russian court expansion stores age and face per child, but creates
        // their four grades from two immediate bytes. Use its unused INIT bank
        // only when such a child actually needs a personal grade.
        const int BankEnd=0x14f1a;
        static readonly byte[] NativeGrades=Hex("157c00220011157c00220012");
        Person[] CourtChildren(){return People.Where(p=>p.Role==Role.CourtChild).ToArray();}
        int HelperOffset(int count){return init+BankEnd-32-4*(count+1);}
        byte[] Helper(int off) {
            int table=InitLoad+off-init+32;
            // A0 is at record+5, after copying age. Look up its low word, or
            // use the terminal 22/22 row. Write the two unaligned fields as bytes.
            return Hex("200843f9"+table.ToString("x8")+"b059670a4a69fffe6704548960f215590011155100124e75");
        }
        byte[] Hook(int off){return Hex("4eb9"+(InitLoad+off-init).ToString("x8")+"4e714e714e71");}
        int Key(Person p){return (InitLoad+p.Record-init+5)&65535;}
        void ReadChildGrades() {
            if(childHook<0 || Match(childHook,NativeGrades))return;
            var kids=CourtChildren();int off=HelperOffset(kids.Length),table=off+32;
            Require(Match(childHook,Hook(off)) && Match(off,Helper(off)),"Не распознан код характеристик детей.");
            foreach(var p in kids) {
                Require(Word(table)==Key(p),"Повреждена таблица характеристик детей.");
                p.Grades=table+2;table+=4;
            }
            Require(Word(table)==0 && Word(table+2)==0x2222,"Повреждён конец таблицы характеристик.");
        }
        void InstallChildGrades() {
            var kids=CourtChildren();int off=HelperOffset(kids.Length),table=off+32;
            Require(childHook>=0 && Match(childHook,NativeGrades) && off>childHook+32 &&
                kids.Select(Key).Distinct().Count()==kids.Length && kids.All(k=>Key(k)!=0) &&
                Bytes.Skip(off).Take(init+BankEnd-off).All(b=>b==0),
                "В этой версии INIT нет свободного места для индивидуальных оценок добавленных детей.");
            Helper(off).CopyTo(Bytes,off);
            foreach(var p in kids) {
                SetWord(table,Key(p));SetWord(table+2,0x2222);p.Grades=table+2;table+=4;
            }
            SetWord(table+2,0x2222);Hook(off).CopyTo(Bytes,childHook);
        }
    }
}
