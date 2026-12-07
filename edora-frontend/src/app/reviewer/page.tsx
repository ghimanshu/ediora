import {redirect} from "next/navigation";
import {currentUser} from "@/lib/session";
import ReviewerWorkspace from "@/components/ReviewerWorkspace";
export const dynamic="force-dynamic";
export default async function Page(){const user=await currentUser();if(!user)redirect("/login");if(user.role!=="reviewer")redirect(user.role==="super_admin"?"/admin":"/dashboard");return <ReviewerWorkspace/>;}
