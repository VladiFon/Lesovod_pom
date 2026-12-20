import android.content.*;
import com.lesovod.mobile.data.local.*;

// Модель хранилища в памяти. Android и запись на устройство не эмулируются.
public class QueueCheck extends Context implements SharedPreferences, SharedPreferences.Editor {
    String raw;
    public SharedPreferences getSharedPreferences(String n,int m){return this;}
    public String getString(String k,String d){return raw==null?d:raw;}
    public Editor edit(){return this;}
    public Editor putString(String k,String v){raw=v;return this;}
    public void apply(){}
    static PendingAction report(String id,int n){
        return new PendingAction(id,PendingActionType.REPORT,1L,"{}","test.jpg",null,n,null);
    }
    public static void main(String[] args){
        QueueCheck prefs=new QueueCheck();
        PendingActionStore store=new PendingActionStore(prefs);
        store.add(report("one",0));
        store.add(report("two",0));
        store=new PendingActionStore(prefs);
        assert store.list().size()==2;
        store.update(report("one",1));
        assert store.list().get(0).getAttempts()==1;
        assert store.list().get(0).getPhotoLocalPath().equals("test.jpg");
        store.remove("one");
        assert store.list().equals(java.util.List.of(report("two",0)));
        System.out.println("STORE_OK");
        prefs.raw=prefs.raw.substring(0,prefs.raw.length()-1);
        assert store.list().isEmpty();
        store.add(report("three",0));
        assert store.list().equals(java.util.List.of(report("three",0)));
        System.out.println("CORRUPTION_REPRODUCED");
    }
}
